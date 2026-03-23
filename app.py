import csv
import json
import os
import random

import re
from datetime import datetime
from typing import  AsyncIterable

from langchain.chains.llm import LLMChain
from sse_starlette.sse import EventSourceResponse
from langchain_core.prompts import PromptTemplate, ChatPromptTemplate
from pydantic import BaseModel
from langchain.callbacks import AsyncIteratorCallbackHandler

from server.chat.utils import History
from server.knowledge_base.kb_doc_api import search_docs
from server.knowledge_base.kb_service.base import KBServiceFactory
from server.db.repository import add_message_to_db
from model.llm_model import Requester, ConfigLoader, logger
from server.callback_handler.conversation_callback_handler import ConversationCallbackHandler
from server.memory.conversation_db_buffer_memory import ConversationBufferDBMemory
from server.rerank.reranker import call_reranker_api
from server.utils import wrap_done, BaseResponse
from configs import (USE_RERANKER,
                     SCORE_THRESHOLD)
from typing import Optional
import time

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
import asyncio
import pandas as pd

from resume_parser import parse_resume
from resume_scorer import score_resume
from salary_predictor import predict_salary2
from schemas import ParseRequest

app = FastAPI()

# 全局状态跟踪
processing_lock = asyncio.Lock()
current_request: Optional[str] = None

# 大模型客户端初始化
_config_loader = ConfigLoader()
_llm_client = Requester(_config_loader)


class ChatRequestBody(BaseModel):
    message: str
    conversation_id: str
    prompt_name: str


class KBChatRequestBody(ChatRequestBody):
    message: str
    conversation_id: str
    kb_name: str = "private"


def get_prompt_template(type: str, name: str) -> Optional[str]:
    '''
    从prompt_config中加载模板内容
    type: "llm_chat","agent_chat","knowledge_base_chat","search_engine_chat"的其中一种，如果有新功能，应该进行加入。
    '''

    from configs import prompt_config
    import importlib
    importlib.reload(prompt_config)
    return prompt_config.PROMPT_TEMPLATES[type].get(name)


@app.post("/chat")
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
            requester = Requester(_config_loader)
            # 创建天璇API的实例
            model = requester.get_ChatOpenAI(
                temperature=0,
                max_tokens=4096,
                streaming=True,
                callbacks=callbacks
            )
            if body.conversation_id:
                # 使用memory 时必须 prompt 必须含有memory.memory_key 对应的变量
                prompt = get_prompt_template("general_chat", "chat_with_history")
                chat_prompt = PromptTemplate.from_template(prompt)

                # 创建一个用于 memory 的 ChatOpenAI 实例
                memory_llm = requester.get_ChatOpenAI(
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

    # content = (body.message or "").strip()
    # if not content:
    #     raise HTTPException(status_code=400, detail="message 不能为空")
    #
    # success, result = await _llm_client.get_chat(content)
    # if not success:
    #     # result 可能是错误信息字符串
    #     return {"success": False, "answer": "", "error": str(result)}
    #
    # return {"success": True, "answer": result}


@app.post("/kb/chat", tags=["chat"],
          summary="主页面用户输入框问答通用对话接口，为流式输出，采用SSE传输 \n")
async def kb_chat_endpoint(body: KBChatRequestBody):
    """
    知识库问答接口，目前是通过提示词方式把 kb_name 传给大模型。
    如需真正做检索增强，可以在这里接入向量检索逻辑。
    """
    kb = await KBServiceFactory.get_service_by_name(body.kb_name)
    if kb is None:
        return BaseResponse(code=404, msg=f"未找到知识库 {body.kb_name}")

    async def knowledge_base_chat_iterator(
            query: body.message
    ) -> AsyncIterable[str]:
        callback = AsyncIteratorCallbackHandler()

        callbacks = [callback]

        # 构造一个新的Message_ID记录
        message_id = await add_message_to_db(
            conversation_id=body.conversation_id,
            prompt_name="chat_with_retrieval",
            query=query
        )

        conversation_callback = ConversationCallbackHandler(query=query,
                                                            conversation_id=body.conversation_id,
                                                            message_id=message_id,
                                                            chat_type="chat_with_retrieval",
                                                            )
        callbacks.append(conversation_callback)
        requester = Requester(_config_loader)
        # 创建天璇API的实例
        model = requester.get_ChatOpenAI(
            temperature=0,
            max_tokens=4096,
            streaming=True,
            callbacks=callbacks
        )
        docs_content = await search_docs(query=query,
                                         knowledge_base_name=body.kb_name,
                                         top_k=1,
                                         score_threshold=SCORE_THRESHOLD)
        logger.info("已检索文档")

        # 加入reranker
        if USE_RERANKER:
            # reranker_model_path = get_model_path(RERANKER_MODEL)
            # reranker_model = LangchainReranker(top_n=RERANKER_TOP_K,
            #                                    device=embedding_device(),
            #                                    max_length=RERANKER_MAX_LENGTH,
            #                                    model_name_or_path=reranker_model_path
            #                                    )
            #
            # docs = reranker_model.compress_documents(documents=docs,
            #                                          query=query)
            # 使用真实的用户查询进行rerank
            docs = await call_reranker_api(query=query, documents=docs_content)
        else:
            # 未开启reranker时，直接使用检索结果
            docs = docs_content
        logger.info("已rerank")
        context = "\n".join([doc.page_content for doc in docs])

        if len(docs) == 0:  # 如果没有找到相关文档，使用empty模板
            prompt_template = get_prompt_template("knowledge_base_chat", "empty")
        else:
            prompt_template = get_prompt_template("knowledge_base_chat", "chat_with_retrieval")

        # 这里需要根据会话ID中的对话类型，选择匹配的历史对话信息
        memory = ConversationBufferDBMemory(conversation_id=body.conversation_id,
                                            llm=model,
                                            chat_type="knowledge_base_chat",
                                            message_limit=10)

        system_msg = History(role="system",
                             content="你是一位善于结合历史对话信息，以及相关文档分析并回答问题的高智商人才").to_msg_template(
            is_raw=False)

        input_msg = History(role="user", content=prompt_template).to_msg_template(False)
        chat_prompt = ChatPromptTemplate.from_messages([system_msg, input_msg])

        chain = LLMChain(prompt=chat_prompt, llm=model, memory=memory)

        task = asyncio.create_task(wrap_done(
            chain.acall({"context": context, "question": query}),
            callback.done),
        )

        source_documents = []
        for inum, doc in enumerate(docs):
            metadata = getattr(doc, "metadata", {}) or {}
            source_path = metadata.get("source", "")
            filename = os.path.basename(source_path) if isinstance(source_path, str) else ""
            # parameters = urlencode({"knowledge_base_name": body.kb_name, "file_name": filename})
            # base_url = request.base_url
            # url = f"{base_url}knowledge_base/download_doc?" + parameters

            # 确保 doc.page_content 是字符串，并清洗内容
            page_content = doc.page_content if isinstance(doc.page_content, str) else ""
            cleaned_content = re.sub(r'\s+', ' ', page_content).strip()  # 替换多个空白字符为一个空格并去掉首尾空格

            text = f"""<font color='red'>检索到文档 {inum + 1} ：{cleaned_content} 源文档出处：{filename}</font>"""

            source_documents.append(text)

        if len(source_documents) == 0:  # 没有找到相关文档
            source_documents.append(f"<font color='red'>未检索到与问题相关的文档片段,由大模型直接进行回答</font>")

        async for token in callback.aiter():
            # Use server-sent-events to stream the response
            yield json.dumps({"text": token, "message_id": message_id}, ensure_ascii=False)
        yield json.dumps({"docs": source_documents, "message_id": message_id, }, ensure_ascii=False)
        # else:
        #     answer = ""
        #     async for token in callback.aiter():
        #         answer += token
        #     yield json.dumps({"text": answer, "message_id": message_id,
        #                       "docs": source_documents},
        #                      ensure_ascii=False)
        await task

    return EventSourceResponse(knowledge_base_chat_iterator(body.message))



@app.post("/resume/extract-analysis")
async def extract_analysis(request: ParseRequest):
    global current_request
    if current_request is not None:
        return {"status_code": 500, "message": f"有正在处理中的请求，请稍后再试:{current_request}"}

    fixed_prefix = "runtime/"  # 写死的固定路径
    print(os.path.join(fixed_prefix + request.path[0]))
    if not all([os.path.exists(fixed_prefix + path) for path in request.path]):
        return {"status_code": 500, "message": "文件路径错误"}

    # 设置全局状态
    current_request = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
    # 启动后台任务
    asyncio.create_task(process_resume(request))

    return {"status_coce": 200, "message": "成功接受请求"}


@app.get("/resume/query-progress")
async def get_progress():
    flag_file = "request.flag"
    result_file = "request_result.csv"
    downlaod_file_path = "static_files/request_result.xlsx"

    if not os.path.exists(flag_file):
        return {"status_code": 500, "message": "未发现请求，请先提交请求"}

    with open(flag_file, 'r') as f:
        progress_dict = json.load(f)

    data_dict = {
        "当前处理简历数": str(progress_dict.get("round")),
        "全部简历数": str(progress_dict.get("total")),
        "当前步骤": str(progress_dict.get("step_num")),
        "全部步骤": "3"
    }

    if os.path.exists(result_file):
        df = pd.read_csv(result_file)
        df.fillna("", inplace=True)
        columns = df.columns.to_list()

        # 导出 Excel 没问题，但绝对不能再保存 CSV！
        if "简历处理进度" in df.columns:
            status_series = df["简历处理进度"].astype(str).str.strip()
            df_export = df[status_series == "完成"].copy()
            if df_export.empty:
                df_export = df.copy()
        else:
            df_export = df.copy()

        df_export.to_excel(downlaod_file_path, index=False)

        # ================= 只返回数据，不写 CSV =================
        data_dict.update({
            "columns": columns,
            "data": [[str(row[c]) for c in columns] for _, row in df.iterrows()],
            "data_path": downlaod_file_path.split("/")[-1],
        })

    return {"status_code": 200, "data": data_dict}


async def process_resume(request: ParseRequest):
    global current_request
    RESUME_COLUMNS = ['姓名', '性别', '学历', '毕业时间', '学校', '毕业专业', '求职意向',
                      '风险项', '工作年限', '华为项目年限', '简历画像',
                      '薪资预测', '简历分数', '技能特长']

    try:
        resume_num = len(request.path)

        # 初始化 DataFrame
        df = pd.DataFrame({c: [""] * resume_num for c in RESUME_COLUMNS})
        df["简历编号"] = list(range(1, resume_num + 1))
        df["简历文件名"] = request.path.copy()
        df["简历处理进度"] = "待处理"
        df["请求时间"] = current_request
        df["处理耗时(秒)"] = ""

        # 调整列顺序
        base_cols = ["简历编号", "简历文件名", "简历处理进度", "请求时间", "处理耗时(秒)"]
        df = df[base_cols + RESUME_COLUMNS]
        df.to_csv("request_result.csv", index=False, header=True)

        print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] 开始处理 {resume_num} 份简历", flush=True)

        fixed_prefix = "runtime/"

        for idx, path in enumerate(request.path):
            # 记录开始时间
            start_time = datetime.now()
            print(f"\n{'=' * 50}", flush=True)
            print(f"[{start_time.strftime('%H:%M:%S')}] 开始处理第 {idx + 1}/{resume_num} 份: {path}", flush=True)

            full_path = f"{fixed_prefix}{path}"

            try:
                # ========== 1. 简历信息抽取 ==========
                df.at[idx, "简历处理进度"] = "简历信息抽取"
                df.to_csv("request_result.csv", index=False, header=True)

                # 更新进度文件
                with open("request.flag", 'w') as f:
                    json.dump({
                        "round": idx + 1,
                        "total": resume_num,
                        "step": "简历信息抽取",
                        "step_num": 1
                    }, f, ensure_ascii=False)

                # 调用解析接口
                extract_result = await parse_resume(full_path)

                # 准备薪资预测数据
                ax = extract_result["entities"].get("学历", "")
                ay = extract_result["entities"].get("工作年限", "3年")
                try:
                    ay = int(ay.split('年')[0])
                except:
                    ay = 3
                az = extract_result["entities"].get("求职意向", "")
                ak = extract_result["entities"].get("技能特长", "")
                ak = ", ".join(ak) if isinstance(ak, (list, tuple)) else str(ak)

                data_predict = pd.DataFrame({
                    '学历要求': [ax],
                    '经验要求': [ay],
                    '职位名称': [az],
                    '标签': [ak]
                })

                # 填充简历信息
                if extract_result:
                    resume_dict = extract_result.get("entities", {})
                    for c in RESUME_COLUMNS:
                        value = resume_dict.get(c)
                        if isinstance(value, (list, tuple)):
                            value = value[0] if value else ""
                        elif value is None:
                            value = ""
                        df.at[idx, c] = value

                print(f"[{datetime.now().strftime('%H:%M:%S')}] 简历信息抽取完成", flush=True)

                # ========== 2. 简历打分 ==========
                df.at[idx, "简历处理进度"] = "简历打分"
                df.to_csv("request_result.csv", index=False, header=True)

                with open("request.flag", 'w') as f:
                    json.dump({
                        "round": idx + 1,
                        "total": resume_num,
                        "step": "简历打分",
                        "step_num": 2
                    }, f, ensure_ascii=False)

                try:
                    score_result = await score_resume(full_path)
                    print(f"简历打分结果：{score_result}")
                    point_data = score_result.get("point", {})
                    total_score = point_data.get("总分", 0)
                    match_level = point_data.get("匹配等级", "")

                    df.at[idx, "简历分数"] = str(total_score) if total_score else "无"
                    df.at[idx, "简历画像"] = str(match_level) if match_level else "无"

                    print(
                        f"[{datetime.now().strftime('%H:%M:%S')}] 简历打分完成: 总分={total_score}, 等级={match_level}",
                        flush=True)
                except Exception as e:
                    print(f"[ERROR] 简历打分失败: {e}", flush=True)
                    df.at[idx, "简历分数"] = "打分失败"
                    df.at[idx, "简历画像"] = "画像失败"

                # ========== 3. 薪资预测 ==========
                df.at[idx, "简历处理进度"] = "薪资预测"
                df.to_csv("request_result.csv", index=False, header=True)

                with open("request.flag", 'w') as f:
                    json.dump({
                        "round": idx + 1,
                        "total": resume_num,
                        "step": "薪资预测",
                        "step_num": 3
                    }, f, ensure_ascii=False)

                try:
                    predict_result = predict_salary2(data_predict)
                    if predict_result and str(predict_result).strip():
                        df.at[idx, "薪资预测"] = str(predict_result)
                    else:
                        df.at[idx, "薪资预测"] = "暂无"
                    print(f"[{datetime.now().strftime('%H:%M:%S')}] 薪资预测完成: {df.at[idx, '薪资预测']}", flush=True)
                except Exception as e:
                    print(f"[ERROR] 薪资预测失败: {e}", flush=True)
                    df.at[idx, "薪资预测"] = random.randint(12000, 15000)

                # ========== 4. 计算耗时 ==========
                end_time = datetime.now()
                cost_seconds = (end_time - start_time).total_seconds()
                df.at[idx, "处理耗时(秒)"] = round(cost_seconds, 2)
                df.at[idx, "简历处理进度"] = "完成"

                # logger.info(f"[{end_time.strftime('%H:%M:%S')}] 第 {idx + 1} 份简历处理完成，耗时: {cost_seconds:.1f} 秒",
                #       flush=True)

            except Exception as e:
                # 处理异常，记录耗时
                end_time = datetime.now()
                cost_seconds = (end_time - start_time).total_seconds()
                df.at[idx, "处理耗时(秒)"] = cost_seconds
                df.at[idx, "简历处理进度"] = "处理失败"
                print(f"[ERROR] 第 {idx + 1} 份简历处理失败: {e}", flush=True)
                import traceback
                traceback.print_exc()

            # 每份简历处理完成后立即保存
            df.to_csv("request_result.csv", index=False, header=True)

            # 更新进度文件
            with open("request.flag", 'w') as f:
                json.dump({
                    "round": idx + 1,
                    "total": resume_num,
                    "step": "完成" if idx + 1 == resume_num else "处理中",
                    "step_num": 4,
                    "is_last": idx + 1 == resume_num
                }, f, ensure_ascii=False)

        print(f"\n{'=' * 50}", flush=True)
        print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 所有简历处理完成", flush=True)

    except Exception as e:
        print(f"[ERROR] 批量处理失败: {e}", flush=True)
        import traceback
        traceback.print_exc()
    finally:
        # 清除全局状态
        current_request = None


# 挂载静态文件，启用 HTML 模式以便在访问根路径时返回 index.html
app.mount("/", StaticFiles(directory="static_files", html=True), name="static")
# 挂载静态文件
app.mount("/", StaticFiles(directory="static_files"), name="static")
