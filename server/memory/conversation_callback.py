import logging

from langchain_core.chat_history import BaseChatMessageHistory
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from typing import List

from configs import logger
# 引入你的模型
from server.db.models.message_model import MessageModel


class CustomDBChatMessageHistory(BaseChatMessageHistory):
    def __init__(self, conversation_id: str, chat_type: str = "general_chat"):
        self.conversation_id = conversation_id
        self.chat_type = chat_type

    async def _get_session(self) -> AsyncSession:
        from server.db.base import AsyncSessionLocal
        return AsyncSessionLocal()

    # --- 修改点 1: 移除 messages 属性，直接重写异步方法 ---
    # 不要再定义 @property messages

    # --- 修改点 2: 重写 aget_messages ---
    async def aget_messages(self) -> List[BaseMessage]:
        """
        直接异步获取消息，避免同步阻塞。
        """
        async with await self._get_session() as session:
            stmt = select(MessageModel).where(
                MessageModel.conversation_id == self.conversation_id,
                MessageModel.chat_type == self.chat_type
            ).order_by(MessageModel.create_time.asc())

            result = await session.execute(stmt)
            db_messages = result.scalars().all()

            langchain_messages = []
            for msg in db_messages:
                if msg.query:
                    langchain_messages.append(HumanMessage(content=msg.query))
                if msg.response:
                    langchain_messages.append(AIMessage(content=msg.response))
            content_list = [msg.content for msg in langchain_messages]
            logger.info(f"历史消息内容: {content_list}")
            # 使用滑动窗口保存前n轮的对话

            return langchain_messages

    async def add_message(self, message: BaseMessage) -> None:
        async with await self._get_session() as session:
            import uuid
            query_content = ""
            response_content = ""

            if isinstance(message, HumanMessage):
                query_content = message.content
            elif isinstance(message, AIMessage):
                response_content = message.content

            m = MessageModel(
                id=str(uuid.uuid4()),
                conversation_id=self.conversation_id,
                chat_type=self.chat_type,
                query=query_content,
                response=response_content,
                metadata={"source": "langchain_history"}
            )
            session.add(m)
            await session.commit()

    async def clear(self) -> None:
        async with await self._get_session() as session:
            # 注意：使用的是 SQLAlchemy 2.0 风格的 delete
            from sqlalchemy import delete
            stmt = delete(MessageModel).where(
                MessageModel.conversation_id == self.conversation_id,
                MessageModel.chat_type == self.chat_type
            )
            await session.execute(stmt)
            await session.commit()