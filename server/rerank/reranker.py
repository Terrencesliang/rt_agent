from typing import List, Dict, Sequence
import logging

logger = logging.getLogger(__name__)
import httpx
from langchain.schema import Document


async def call_reranker_api(
        query: str,
        documents: Sequence[Document],  # 输入原始Document对象列表（含元数据）
        top_n: int = 3  # 需返回的Top-K相关文档数
) -> List[Document]:
    """
    调用重排序API，适配实际返回格式（results含index和relevance_score），返回排序后的Document列表

    :param query: 用户查询文本
    :param documents: 待重排序的原始Document对象列表
    :param top_n: 需保留的Top-K相关文档数
    :return: 排序后的Document列表（含relevance_score元数据）
    """
    # 1. 预处理：提取原始文档文本和列表（用于后续通过index匹配）
    doc_list = list(documents)  # 转为列表，支持下标访问
    # 提取文档文本（仅用于API请求，原始文档通过index匹配）
    document_texts = [doc.page_content for doc in doc_list]

    # 2. 构造API请求参数（与原逻辑一致）
    api_payload = {
        "model": "Bge-Reranker-Large",
        "query": query,
        "documents": document_texts  # 传入提取的文档文本列表
    }

    api_headers = {
        "Authorization": "Bearer sk-Tp3FyE2GPNL6f9dmm1mYaKSeeUXUjYqWuDW1oaLOyQGYWV92",
        "Content-Type": "application/json",
        "User-Agent": "Apifox/1.0.0 (https://apifox.com)",
        "Accept": "*/*",
        "Connection": "keep-alive"
    }

    # 3. 发送异步API请求
    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            response = await client.post(
                url="https://ipsapro.isoftstone.com/thor/v1/rerank",
                json=api_payload,
                headers=api_headers
            )
            response.raise_for_status()  # 非2xx状态码抛异常
            result = response.json()
            logger.info(f"API 原始返回结果：{result}")

            # 3.1 提取核心排序数据（适配实际字段：results）
            ranking_results = result.get("results", [])
            # 3.2 提取Token用量信息（可选，用于日志或监控）
            usage_info = result.get("usage", {})
            logger.info(f"API Token 用量：{usage_info}")

        except Exception as e:
            logger.error(f"API 调用失败：{str(e)}")
            raise  # 向上抛出异常，让调用方处理

    # 4. 处理排序结果：实现Top-K筛选和原始文档映射（核心修改部分）
    # 4.1 计算实际需要保留的文档数（避免top_n超过排序结果总数）
    total_ranked = len(ranking_results)
    top_k = top_n if top_n < total_ranked else total_ranked
    if top_k == 0:
        logger.warning("API返回空排序结果，返回空列表")
        return []

    # 4.2 筛选Top-K结果（API返回的results已按relevance_score降序排列，直接取前top_k个）
    top_ranking = ranking_results[:top_k]

    # 4.3 通过index匹配原始Document，添加相关性分数元数据
    final_results = []
    for rank_item in top_ranking:
        # 从API结果中获取原始文档的下标（index）和相关性分数
        original_index = rank_item.get("index")
        relevance_score = rank_item.get("relevance_score", 0.0)  # 默认分数0.0

        # 校验index有效性（避免下标越界）
        if not isinstance(original_index, int) or original_index < 0 or original_index >= len(doc_list):
            logger.warning(f"无效的文档index：{original_index}，跳过该结果")
            continue

        # 获取原始Document对象，复制并添加分数元数据（避免修改原对象）
        original_doc = doc_list[original_index]
        # 合并原始元数据和分数（若原元数据已有relevance_score，会被覆盖）
        scored_doc = Document(
            page_content=original_doc.page_content,
            metadata={**original_doc.metadata, "relevance_score": relevance_score}
        )
        final_results.append(scored_doc)

    return final_results
