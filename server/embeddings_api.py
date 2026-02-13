from typing import List, Dict
from langchain.docstore.document import Document
import numpy as np

from model.llm_model import ConfigLoader, Requester, logger
from server.utils import BaseResponse


async def embed_texts(texts: List[str]) -> BaseResponse:
    """
    对文本进行向量化，返回数据格式BaseResponse（data=List[List[float]])
    注意：get_embedding 接受单个字符串，所以需要循环处理多个文本
    """
    config = ConfigLoader()
    client = Requester(config)

    embeddings = []
    for text in texts:
        status, embedding = await client.get_embedding(text)
        if not status:
            logger.error(f"文本嵌入失败: {text[:50]}...")
            # 返回空向量作为占位符
            embeddings.append(np.array([], dtype=np.float32).tolist())
        else:
            embeddings.append(embedding.tolist() if isinstance(embedding, np.ndarray) else embedding)

    return BaseResponse(code=200, data=embeddings, msg="success")


async def embed_documents(
        docs: List[Document]
) -> Dict:
    texts = [x.page_content for x in docs]
    metadatas = [x.metadata for x in docs]
    embeddings_response = await embed_texts(texts=texts)

    # 检查是否嵌入成功
    if embeddings_response.code != 200 or embeddings_response.data is None:
        logger.error(f"嵌入失败: {embeddings_response.msg}")
        raise ValueError(f"文本嵌入失败: {embeddings_response.msg}")

    embeddings = embeddings_response.data

    # 确保embeddings是列表格式且不为空
    if not embeddings or not isinstance(embeddings, list):
        logger.error(f"嵌入结果格式错误: {type(embeddings)}")
        raise ValueError("嵌入结果格式错误")

    return {
        "texts": texts,
        "embeddings": embeddings,
        "metadatas": metadatas,
    }