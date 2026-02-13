import asyncio
import logging
import os
from typing import Awaitable, Any, Literal, List

import pydantic
from pydantic import BaseModel

from configs import KB_ROOT_PATH, EMBEDDING_DEVICE, log_verbose
from model.llm_model import logger, ConfigLoader

# 初始化配置加载器
_config_loader = ConfigLoader()
def load_local_embeddings(model: str = None, device: str = None):
    '''
    从缓存中加载embeddings，可以避免多线程时竞争加载。
    '''
    from server.knowledge_base.kb_cache.base import embeddings_pool

    if device is None:
        device = embedding_device()
    model = "text-embedding-ada-002"
    return embeddings_pool.load_embeddings(model=model, device=device)
def get_model_path(model: str = None) -> str:
    """
    根据模型名称获取模型路径或API密钥
    根据本地API设置，返回配置中的embedding模型相关信息
    """
    if model is None:
        # 返回默认的embedding模型名称
        return _config_loader.get_config_value('erniebot', 'model_name') or 'text-embedding-ada-002'
    
    # 如果是 text-embedding-ada-002，返回API密钥
    if model == "text-embedding-ada-002":
        return _config_loader.get_config_value('api_config', 'Authorization') or ""
    
    # 对于其他模型，返回模型名称本身（用于HuggingFace模型）
    return model
def embedding_device(device: str = None) -> Literal["cuda", "mps", "cpu"]:
    device = device or EMBEDDING_DEVICE
    if device not in ["cuda", "mps", "cpu"]:
        device = detect_device()
    return device

def list_embed_models() -> List[str]:
    '''
    get names of configured embedding models
    '''
    # 返回配置中的embedding模型列表
    default_model = _config_loader.get_config_value('erniebot', 'model_name') or 'text-embedding-ada-002'
    return [default_model]


def list_online_embed_models() -> List[str]:
    """
    列出在线embedding模型列表
    根据本地API配置返回可用的embedding模型
    """
    default_model = _config_loader.get_config_value('erniebot', 'model_name') or 'text-embedding-ada-002'
    return [default_model]
def detect_device() -> Literal["cuda", "mps", "cpu"]:
    try:
        import torch
        if torch.cuda.is_available():
            return "cuda"
        if torch.backends.mps.is_available():
            return "mps"
    except:
        pass
    return "cpu"
def list_kbs_from_folder():
    return [f for f in os.listdir(KB_ROOT_PATH)
            if os.path.isdir(os.path.join(KB_ROOT_PATH, f))]

def torch_gc():
    try:
        import torch
        if torch.cuda.is_available():
            # with torch.cuda.device(DEVICE):
            torch.cuda.empty_cache()
            torch.cuda.ipc_collect()
        elif torch.backends.mps.is_available():
            try:
                from torch.mps import empty_cache
                empty_cache()
            except Exception as e:
                msg = ("如果您使用的是 macOS 建议将 pytorch 版本升级至 2.0.0 或更高版本，"
                       "以支持及时清理 torch 产生的内存占用。")
                logger.error(f'{e.__class__.__name__}: {msg}',
                             exc_info=e if log_verbose else None)
    except Exception:
        ...
class BaseResponse(BaseModel):
    code: int = pydantic.Field(200, description="API status code")
    msg: str = pydantic.Field("success", description="API status message")
    data: Any = pydantic.Field(None, description="API data")

    class Config:
        schema_extra = {
            "example": {
                "status": 200,
                "msg": "success",
            }
        }


async def wrap_done(fn: Awaitable, event: asyncio.Event):
    """Wrap an awaitable with a event to signal when it's done or an exception is raised."""
    try:
        await fn
    except Exception as e:
        logging.exception(e)
        msg = f"Caught exception: {e}"
        # 重新抛出异常，让调用者知道发生了错误
        raise
    finally:
        # Signal the aiter to stop.
        event.set()
