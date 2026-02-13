import json
import os
<<<<<<< HEAD
import re
from datetime import datetime
from typing import Optional, AsyncIterable
import time
from urllib.parse import urlencode

from langchain.chains.llm import LLMChain
from sse_starlette.sse import EventSourceResponse
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from langchain_core.prompts import PromptTemplate, ChatPromptTemplate
from pydantic import BaseModel
import asyncio
import pandas as pd
from langchain.callbacks import AsyncIteratorCallbackHandler

from server.chat.utils import History
from server.knowledge_base.kb_doc_api import search_docs
from server.knowledge_base.kb_service.base import KBServiceFactory
from server.db.repository import add_message_to_db
from resume_parser import parse_resume
from resume_scorer import score_resume
from salary_predictor import predict_salary2
from schemas import ParseRequest
from model.llm_model import Requester, ConfigLoader, logger
from server.callback_handler.conversation_callback_handler import ConversationCallbackHandler
from server.memory.conversation_db_buffer_memory import ConversationBufferDBMemory
from server.rerank.reranker import call_reranker_api
from server.utils import wrap_done, BaseResponse
from configs import (USE_RERANKER,
                     SCORE_THRESHOLD)
=======
from typing import Optional
import time

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
import asyncio
import pandas as pd

from resume_parser import parse_resume
from resume_scorer import score_resume
from salary_predictor import predict_salary2
from schemas import ParseRequest, ProgressResponse, ResultResponse
>>>>>>> ba8f7ed2d439d0aeac02645bc4ff4958a15ae411

app = FastAPI()

# 全局状态跟踪
processing_lock = asyncio.Lock()
current_request: Optional[str] = None

<<<<<<< HEAD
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

=======
>>>>>>> ba8f7ed2d439d0aeac02645bc4ff4958a15ae411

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
    downlaod_file_path = "static_files/request_result.xlsx"  # 下载文件放到前端页面路径下

    if not os.path.exists(flag_file):
        return {"status_code": 500, "message": "未发现请求，请先提交请求"}

    print("into get_progress")
    # 加载进度信息
    with open(flag_file, 'r') as f:
        progress_dict = json.load(f)

    print("request_flag:\n", progress_dict)

    data_dict = {
        "当前处理简历数": str(progress_dict.get("round")),
        "全部简历数": str(progress_dict.get("total")),
        "当前步骤": str(progress_dict.get("step_num")),
        "全部步骤": "3"
    }

    if os.path.exists(result_file):
<<<<<<< HEAD
        # 读取全部结果，用于前端进度展示
        df = pd.read_csv(result_file)
        df.fillna("", inplace=True)
        columns = df.columns.to_list()

        # 仅将“简历处理进度”为【完成】的记录写入下载的 Excel；
        # 如果当前还没有完成的记录，则退回到导出全部，避免结果为空让人困惑。
        if "简历处理进度" in df.columns:
            status_series = df["简历处理进度"].astype(str).str.strip()
            df_export = df[status_series == "完成"].copy()
            if df_export.empty:
                df_export = df.copy()
        else:
            df_export = df.copy()

        df_export.to_excel(downlaod_file_path, index=False)

=======
        df = pd.read_csv(result_file)
        df.to_excel(downlaod_file_path, index=False)
        df.fillna("", inplace=True)
        columns = df.columns.to_list()
>>>>>>> ba8f7ed2d439d0aeac02645bc4ff4958a15ae411
        data_dict.update({
            "columns": columns,
            "data": [[str(row[c]) for c in columns] for row in df.to_dict(orient='records')],
            "data_path": downlaod_file_path.split("/")[-1],
        })

        # print("状态信息:\n", data_dict)
        # data_str = json.dumps(data_dict, ensure_ascii=False)

    return {"status_code": 200, "data": data_dict}


async def process_resume(request: ParseRequest):
    global current_request
    RESUME_COLUMNS = ['姓名', '性别', '学历', '毕业时间', '毕业专业', '求职意向', '工作年限',
                      '华为项目年限', '简历画像', '薪资预测', '简历分数', '技能特长']
    try:
        resume_num = len(request.path)
        # 初始化状态
        d = dict(zip(
            RESUME_COLUMNS,
            [[" "] * resume_num] * len(RESUME_COLUMNS)
        ))
        df = pd.DataFrame(
            d,
            columns=RESUME_COLUMNS
        )
        df["简历编号"] = list(range(1, resume_num + 1))
        df["简历文件名"] = [path for path in request.path]
        df["简历处理进度"] = "待处理"
        df["请求时间"] = current_request
        df = df[["简历编号", "简历文件名", "简历处理进度", "请求时间"] + RESUME_COLUMNS]
        df.to_csv("request_result.csv", index=False, header=True)

        current_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
        print(f"[{current_time}]处理前：\n", df)

        fixed_prefix = "runtime/"  # 写死的固定路径
        for idx, path in enumerate(request.path):
            path = f"{fixed_prefix}{path}"
            # 简历信息抽取
            df.loc[df.index == idx, "简历处理进度"] = "简历信息抽取"
            df.to_csv("request_result.csv", index=False, header=True)

            with open("request.flag", 'w') as f:
                progress_dict = {  # 保存进度信息
                    "round": idx + 1,
                    "total": resume_num,
                    "step": "简历信息抽取",
                    "step_num": 1
                }
                json_str = json.dumps(progress_dict, ensure_ascii=False)
                f.write(json_str)
<<<<<<< HEAD
            extract_result = await parse_resume(path)
=======
            extract_result = parse_resume(path)
>>>>>>> ba8f7ed2d439d0aeac02645bc4ff4958a15ae411
            ax = extract_result["entities"]["学历"]
            ay = extract_result["entities"]["工作年限"]
            ay = int(ay.split('年')[0])
            az = extract_result["entities"]["求职意向"]
            ak = extract_result["entities"]["技能特长"]
            ak = ", ".join(ak) if isinstance(ak, (list, tuple)) else str(ak)
            data_predict = pd.DataFrame({
                '学历要求': [ax],
                '经验要求': [ay],
                '职位名称': [az],
                '标签': [ak]
            })
            if extract_result:
                resume_dict = extract_result.get("entities", {})
                for c in RESUME_COLUMNS:
                    value = resume_dict.get(c)
                    # 如果值是列表，取第一个元素，否则直接使用该值
                    if isinstance(value, (list, tuple)):
                        value = value[0] if value else ""
                    df.loc[df.index == idx, c] = value

            df.loc[df.index == idx, "简历处理进度"] = "简历打分"
            df.to_csv("request_result.csv", index=False, header=True)
            current_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            print(f"[{idx + 1}/{resume_num}][{current_time}]简历信息抽取处理：\n", df)

            # 简历打分
            with open("request.flag", 'w') as f:
<<<<<<< HEAD
                progress_dict = {
=======
                progress_dict = {  # 保存进度信息
>>>>>>> ba8f7ed2d439d0aeac02645bc4ff4958a15ae411
                    "round": idx + 1,
                    "total": resume_num,
                    "step": "简历打分",
                    "step_num": 2
                }
                json_str = json.dumps(progress_dict, ensure_ascii=False)
                f.write(json_str)
<<<<<<< HEAD

            # 简历打分核心逻辑（优化后）
            try:
                score_result = await score_resume(path)
                current_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
                print(f"[{current_time}] score_resume 原始返回：", score_result)

                # 安全解析数据
                score_result = score_result.get('point', {}) if isinstance(score_result, dict) else {}
                total_score = score_result.get("总分", [None])[0]
                match_level = score_result.get("匹配等级", [None])[0]

                # 赋值
                if total_score is not None:
                    df.iloc[idx, df.columns.get_loc("简历分数")] = str(total_score)
                if match_level is not None:
                    df.iloc[idx, df.columns.get_loc("简历画像")] = str(match_level)

                print(f"[{current_time}] 简历打分结果：总分={total_score}, 匹配等级={match_level}")
            except Exception as e:
                print(f"[{current_time}] 简历打分环节报错：", str(e))
                df.iloc[idx, df.columns.get_loc("简历分数")] = "打分失败"
                df.iloc[idx, df.columns.get_loc("简历画像")] = "画像失败"

            df.iloc[idx, df.columns.get_loc("简历处理进度")] = "薪资预测"
=======
            score_result = score_resume(path)
            score_result = score_result['point'] if score_result['point'] else score_result
            current_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            print(f"[{current_time}]简历打分结果:", score_result)
            if score_result:
                df.loc[df.index == idx, "简历分数"] = str(score_result.get("总分", "")[0])
                df.loc[df.index == idx, "简历画像"] = str(score_result.get("匹配等级", "")[0])

            df.loc[df.index == idx, "简历处理进度"] = "薪资预测"
>>>>>>> ba8f7ed2d439d0aeac02645bc4ff4958a15ae411
            df.to_csv("request_result.csv", index=False, header=True)
            current_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            print(f"[{idx + 1}/{resume_num}][{current_time}]简历打分处理：\n", df)

            # 薪资预测
            with open("request.flag", 'w') as f:
<<<<<<< HEAD
                progress_dict = {
                    "round": idx + 1,
                    "total": resume_num,
                    "step": "薪资预测",
                    "step_num": 3  # 这里 step_num 之前写的 2，建议改成 3（和步骤对应）
=======
                progress_dict = {  # 保存进度信息
                    "round": idx + 1,
                    "total": resume_num,
                    "step": "薪资预测",
                    "step_num": 2
>>>>>>> ba8f7ed2d439d0aeac02645bc4ff4958a15ae411
                }
                json_str = json.dumps(progress_dict, ensure_ascii=False)
                f.write(json_str)

<<<<<<< HEAD
            try:
                current_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
                print(f"[{current_time}] data_predict 数据：", data_predict)

                predict_result = predict_salary2(data_predict)
                print(f"[{current_time}] predict_salary2 返回：", predict_result)

                # 赋值
                if predict_result and str(predict_result).strip():
                    df.iloc[idx, df.columns.get_loc("薪资预测")] = str(predict_result) + "K/月"
                else:
                    df.iloc[idx, df.columns.get_loc("薪资预测")] = "暂无"
            except Exception as e:
                print(f"[{current_time}] 薪资预测环节报错：", str(e))
                df.iloc[idx, df.columns.get_loc("薪资预测")] = "预测失败"

            # 关键修复1：更新进度时，明确标记当前行是否为最后一行
            with open("request.flag", 'w') as f:
                progress_dict = {
                    "round": idx + 1,
                    "total": resume_num,
                    "step": "完成",
                    "step_num": 4,
                    "is_last": idx + 1 == resume_num  # 新增：标记是否为最后一行
                }
                json_str = json.dumps(progress_dict, ensure_ascii=False)
                f.write(json_str)

            df.iloc[idx, df.columns.get_loc("简历处理进度")] = "完成"

            df.to_csv("request_result.csv", index=False, header=True)

            if idx + 1 == resume_num:
                # 读取 CSV 文件，确认行数是否正确
                with open("request_result.csv", 'r', encoding='utf-8') as f:
                    reader = csv.reader(f)
                    rows = list(reader)
                    actual_rows = len(rows) - 1  # 减去表头
                    print(f"[{current_time}] 最后一行处理完成，CSV 实际行数：{actual_rows}，预期行数：{resume_num}")
                    if actual_rows != resume_num:
                        print(f"警告：CSV 行数不匹配，可能存在数据缺失！")

            current_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            print(f"[{idx + 1}/{resume_num}][{current_time}]薪资预测处理完成：\n", df.iloc[idx])
=======
            predict_result = predict_salary2(data_predict)
            # predict_result = "10000"  # mock data
            df.loc[df.index == idx, "薪资预测"] = predict_result
            df.loc[df.index == idx, "简历处理进度"] = "完成"
            df.to_csv("request_result.csv", index=False, header=True)
            current_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            print(f"[{idx + 1}/{resume_num}][{current_time}]薪资预测处理：\n", df)
>>>>>>> ba8f7ed2d439d0aeac02645bc4ff4958a15ae411

    finally:
        # 清除全局状态
        current_request = None


<<<<<<< HEAD
# 挂载静态文件，启用 HTML 模式以便在访问根路径时返回 index.html
app.mount("/", StaticFiles(directory="static_files", html=True), name="static")
=======
# 挂载静态文件
app.mount("/", StaticFiles(directory="static_files"), name="static")
>>>>>>> ba8f7ed2d439d0aeac02645bc4ff4958a15ae411
