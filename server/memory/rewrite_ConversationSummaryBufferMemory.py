import asyncio
from typing import Any, Dict, List, Optional
from langchain.memory import ConversationSummaryBufferMemory
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langchain_core.language_models import BaseLanguageModel
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

from server.db.base import AsyncSessionLocal
from server.db.models.message_model import MessageModel
from sqlalchemy.future import select
from sqlalchemy import delete


class AsyncSummaryBufferDBMemory(ConversationSummaryBufferMemory):
    """
    异步版本的 ConversationSummaryBufferMemory
    结合了滑动窗口（保留最近 N 轮）和摘要（压缩旧历史）的功能
    """

    def __init__(
            self,
            conversation_id: str,
            chat_type: str,
            llm: BaseLanguageModel,
            max_token_limit: int = 2000,  # 超过这个 token 数，旧对话会被压缩成摘要
            moving_summary_buffer_size: int = 10,  # 保留最近 N 轮对话不压缩
            **kwargs: Any
    ):
        # 初始化父类
        super().__init__(
            llm=llm,
            max_token_limit=max_token_limit,
            moving_summary_buffer_size=moving_summary_buffer_size,
            return_messages=True,  # 返回 Message 对象而不是字符串
            **kwargs
        )
        self.conversation_id = conversation_id
        self.chat_type = chat_type
        self.buffer = []  # 内存中的临时缓冲区

    async def _get_session(self):
        return AsyncSessionLocal()

    # --- 1. 读取历史 (Load) ---
    async def aload_memory_variables(self, inputs: Dict[str, Any]) -> Dict[str, Any]:
        """
        从数据库加载：摘要 + 最近的原始消息
        """
        async with await self._get_session() as session:
            # 1. 获取已保存的摘要 (假设存了一条特殊的系统消息)
            summary_stmt = select(MessageModel).where(
                MessageModel.conversation_id == self.conversation_id,
                MessageModel.chat_type == self.chat_type,
                MessageModel.metadata['type'].as_string() == "summary"  # 假设 metadata 中标记了类型
            )
            result = await session.execute(summary_stmt)
            summary_row = result.scalars().first()

            self.buffer = []
            if summary_row and summary_row.response:
                # 将摘要作为 SystemMessage 放入缓冲区头部
                self.buffer.append(SystemMessage(content=summary_row.response))

            # 2. 获取最近的原始消息 (根据 moving_summary_buffer_size 限制数量)
            # 注意：这里我们取多一倍的数量以防万一，具体逻辑由父类的 prune 方法处理
            messages_stmt = select(MessageModel).where(
                MessageModel.conversation_id == self.conversation_id,
                MessageModel.chat_type == self.chat_type,
                MessageModel.metadata['type'].as_string() != "summary"
            ).order_by(MessageModel.create_time.desc()).limit(self.moving_summary_buffer_size * 2)

            result = await session.execute(messages_stmt)
            db_messages = result.scalars().all()

            # 倒序排列（从旧到新）
            for msg in reversed(db_messages):
                if msg.query:
                    self.buffer.append(HumanMessage(content=msg.query))
                if msg.response:
                    self.buffer.append(AIMessage(content=msg.response))

        return {self.memory_key: self.buffer}

    # --- 2. 保存历史 (Save) ---
    async def asave_context(self, inputs: Dict[str, Any], outputs: Dict[str, Any]) -> None:
        """
        保存新对话，并检查是否需要压缩摘要
        """
        # 1. 先将新对话加入缓冲区
        output_content = outputs.get("output", "")
        if output_content:
            self.buffer.append(AIMessage(content=output_content))

        # 2. 触发父类的逻辑：检查是否超出 token 限制，如果超出则压缩旧对话
        # 注意：父类的 save_context 会调用 _predict_new_summary
        await super().asave_context(inputs, outputs)

        # 3. 持久化到数据库
        async with await self._get_session() as session:
            # A. 保存/更新 摘要
            # 提取缓冲区中的第一个消息（如果是 SystemMessage，那就是摘要）
            current_summary = ""
            if self.buffer and isinstance(self.buffer[0], SystemMessage):
                current_summary = self.buffer[0].content

            # 查找旧摘要
            summary_stmt = select(MessageModel).where(
                MessageModel.conversation_id == self.conversation_id,
                MessageModel.chat_type == self.chat_type,
                MessageModel.metadata['type'].as_string() == "summary"
            )
            result = await session.execute(summary_stmt)
            existing_summary = result.scalars().first()

            if current_summary:
                if existing_summary:
                    existing_summary.response = current_summary
                else:
                    # 创建新摘要记录
                    import uuid
                    new_summary = MessageModel(
                        id=str(uuid.uuid4()),
                        conversation_id=self.conversation_id,
                        chat_type=self.chat_type,
                        query="Conversation Summary",
                        response=current_summary,
                        metadata={"type": "summary"}
                    )
                    session.add(new_summary)

            # B. 清理数据库中的旧消息
            # 我们只保留最近 N 轮对话在数据库中，其余的依靠摘要
            # 这里简单起见，我们保留最近 moving_summary_buffer_size 轮
            # 实际生产中可能需要更复杂的逻辑来匹配数据库行
            # 这里演示：删除除了最近 N 条之外的所有非摘要消息

            # 获取需要保留的 ID 列表
            keep_count = self.moving_summary_buffer_size * 2  # 稍微多留一点余量
            msgs_stmt = select(MessageModel.id).where(
                MessageModel.conversation_id == self.conversation_id,
                MessageModel.chat_type == self.chat_type,
                MessageModel.metadata['type'].as_string() != "summary"
            ).order_by(MessageModel.create_time.desc()).limit(keep_count)

            result = await session.execute(msgs_stmt)
            keep_ids = [row.id for row in result.scalars().all()]

            # 删除不在 keep_ids 中的旧消息
            if keep_ids:
                delete_stmt = delete(MessageModel).where(
                    MessageModel.conversation_id == self.conversation_id,
                    MessageModel.chat_type == self.chat_type,
                    MessageModel.metadata['type'].as_string() != "summary",
                    ~MessageModel.id.in_(keep_ids)
                )
                await session.execute(delete_stmt)

            await session.commit()

    # --- 3. 清空 (Clear) ---
    async def aclear(self) -> None:
        self.buffer = []
        async with await self._get_session() as session:
            stmt = delete(MessageModel).where(
                MessageModel.conversation_id == self.conversation_id,
                MessageModel.chat_type == self.chat_type
            )
            await session.execute(stmt)
            await session.commit()