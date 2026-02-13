import json
import os
import re
from datetime import datetime
from typing import Optional, AsyncIterable
import time
from urllib.parse import urlencode

from langchain.chains.llm import LLMChain
from sse_starlette.sse import EventSourceResponse
from fastapi import FastAPI, HTTPException, Depends
from fastapi.staticfiles import StaticFiles
from langchain_core.prompts import PromptTemplate, ChatPromptTemplate
from pydantic import BaseModel
import asyncio
import pandas as pd
from langchain.callbacks import AsyncIteratorCallbackHandler

from configs import SCORE_THRESHOLD, USE_RERANKER
from server.chat.utils import History
from server.db.repository import add_message_to_db
from resume_parser import parse_resume
from resume_scorer import score_resume
from salary_predictor import predict_salary2
from schemas import ParseRequest
from model.llm_model import Requester, ConfigLoader, logger
from server.callback_handler.conversation_callback_handler import ConversationCallbackHandler
from server.knowledge_base.kb_doc_api import search_docs
from server.knowledge_base.kb_service.base import KBServiceFactory
from server.memory.conversation_db_buffer_memory import ConversationBufferDBMemory
from server.rerank.reranker import call_reranker_api
from server.utils import wrap_done, BaseResponse
from server.db.models.user_model import UserModel
from server.db.session import get_async_db
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import bcrypt

async def chat_endpoint(body: ChatRequestBody):
    """
    通用大模型聊天接口，前端大模型对话面板调用。
    """

    async def chat_iterator() -> AsyncIterable[str]:
        message_id = None
        try:
            callback = AsyncIteratorCallbackHandler()
            callbacks = [callback]
            memory = None

            # 构造一个新的message记录
            message_id = await add_message_to_db(body.message, body.conversation_id, body.prompt_name)

            conversation_callback = ConversationCallbackHandler(query=body.message,
                                                                conversation_id=body.conversation_id,
                                                                message_id=message_id,
                                                                chat_type=body.prompt_name,
                                                                )
            callbacks.append(conversation_callback)

            # 获取 prompt 模板
            prompt = get_prompt_template("general_chat", "chat_with_history")
            if not prompt:
                # 如果没有找到模板，使用默认模板
                prompt = "当前问题：\n{input}\n"

            chat_prompt = PromptTemplate.from_template(prompt)

            # 创建天璇API的实例
            model = _llm_client.get_ChatOpenAI(
                temperature=0,
                max_tokens=4096,
                streaming=True,
                callbacks=callbacks
            )

            history = []
            if body.conversation_id:
                # 创建一个用于 memory 的 ChatOpenAI 实例
                memory_llm = _llm_client.get_ChatOpenAI(
                    temperature=0,
                    max_tokens=4096,
                )

                # 根据conversation_id 获取message 列表进而拼凑 memory
                memory = ConversationBufferDBMemory(
                    conversation_id=body.conversation_id,
                    llm=memory_llm,
                    chat_type="general_chat",
                    message_limit=10
                )

                # 获取历史记录
                history = memory.load_memory_variables({})
                history = history.get("history", [])

            # 使用 RunnableSequence 替代 LLMChain
            chain = chat_prompt | model

            # Begin a task that runs in the background.
            task = asyncio.create_task(wrap_done(
                chain.ainvoke({
                    "input": body.message,
                    "history": history if body.conversation_id else []
                }),
                callback.done),
            )

            async for token in callback.aiter():
                # Use server-sent-events to stream the response
                yield json.dumps(
                    {"text": token, "message_id": message_id},
                    ensure_ascii=False)
            # else:
            #     answer = ""
            #     async for token in callback.aiter():
            #         answer += token
            #     yield json.dumps(
            #         {"text": answer, "message_id": message_id},
            #         ensure_ascii=False)

            await task
        except Exception as e:
            logger.error(f"Chat error: {str(e)}", exc_info=True)
            if message_id:
                yield json.dumps(
                    {"text": f"发生错误: {str(e)}", "message_id": message_id},
                    ensure_ascii=False
                )
            else:
                yield json.dumps(
                    {"text": f"发生错误: {str(e)}", "message_id": "error"},
                    ensure_ascii=False
                )

    return EventSourceResponse(chat_iterator())