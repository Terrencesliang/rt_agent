import asyncio

import aiohttp
import requests
import numpy as np
import json
from typing import Dict, List, Tuple, Any, Callable
import logging
from aiohttp import ClientSession, ClientResponseError
from aiohttp.client_exceptions import ContentTypeError
from langchain_openai import ChatOpenAI

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class Requester:
    """与大语言模型API交互的请求类，支持文本生成和文本嵌入功能"""

    def __init__(self, config_yaml, request_url: str = None):
        """初始化请求器"""
        self.config = config_yaml
        self.default_user_agent = config_yaml.get_config_value('api_config', 'User-Agent') or "MyApp/1.0"
        self.current_user_agent = self.default_user_agent
        self.erniebot_url = config_yaml.get_config_value('erniebot', 'url')
        self.request_url = request_url or config_yaml.get_config_value('api_config', 'url')
        self.default_ua_platform = config_yaml.get_config_value('api_config', 'sec-ch-ua-platform') or "Windows"
        self.current_ua_platform = self.default_ua_platform
        self.logger = logger

    def set_ua_platform(self, platform: str):
        """动态设置 sec-ch-ua-platform"""
        valid_platforms = ["Windows", "macOS", "Linux", "Android", "iOS"]
        if platform in valid_platforms:
            self.current_ua_platform = platform
            self.logger.info(f"sec-ch-ua-platform 设置为: {platform}")
        else:
            self.logger.warning(f"不支持的平台: {platform}, 使用默认值: {self.default_ua_platform}")

    def reset_ua_platform(self):
        """重置为默认 sec-ch-ua-platform"""
        self.current_ua_platform = self.default_ua_platform
        self.logger.info(f"sec-ch-ua-platform 重置为默认值: {self.default_ua_platform}")

    def set_user_agent(self, user_agent: str):
        """动态设置 User-Agent"""
        self.current_user_agent = user_agent
        self.logger.info(f"User-Agent 设置为: {user_agent}")

    def reset_user_agent(self):
        """重置为默认 User-Agent"""
        self.current_user_agent = self.default_user_agent
        self.logger.info(f"User-Agent 重置为默认值: {self.default_user_agent}")

    async def _handle_response(self, response: aiohttp.ClientResponse) -> Tuple[bool, Any]:
        """处理API响应，统一错误处理逻辑"""
        try:
            # aiohttp 需要手动检查状态码
            if response.status >= 400:
                response_text = await response.text()
                self.logger.error(f"HTTP错误: {response.status}, 响应内容: {response_text}")
                return False, {
                    "error": f"HTTP错误: {response.status}",
                    "response": response_text
                }

            try:
                response_json = await response.json()
                return True, response_json
            except ContentTypeError:
                # 处理非JSON响应
                response_text = await response.text()
                self.logger.error(f"响应不是有效的JSON格式，响应内容: {response_text}")
                return False, {
                    "error": "响应不是有效的JSON格式",
                    "response": response_text
                }
        except ClientResponseError as http_err:
            response_text = await response.text() if response.status else ""
            self.logger.error(f"HTTP错误: {http_err.status} - {http_err.message}, 响应内容: {response_text}")
            return False, {
                "error": f"HTTP错误: {http_err.status} - {http_err.message}",
                "response": response_text
            }
        except json.JSONDecodeError as json_err:
            response_text = await response.text() if response else ""
            self.logger.error(f"JSON解析错误: {json_err}, 响应内容: {response_text}")
            return False, {
                "error": f"JSON解析错误: {json_err}",
                "response": response_text
            }
        except Exception as e:
            self.logger.error(f"处理响应时发生未知错误: {e}")
            return False, {"error": f"处理响应时发生未知错误: {e}"}

    async def get_data(self, request_url: str, json_data: Dict[str, Any], head_param: Dict[str, str]) -> Tuple[
        bool, Any]:
        """发送POST请求并获取数据"""
        timeout = aiohttp.ClientTimeout(connect=10, sock_read=30)
        self.logger.info(
            f"发送请求到: {request_url}, UA: {head_param.get('User-Agent')}, 平台: {head_param.get('sec-ch-ua-platform')}")

        async with ClientSession(timeout=timeout) as session:
            try:
                async with session.post(
                        request_url,
                        json=json_data,
                        headers=head_param
                ) as response:
                    return await self._handle_response(response)
            except Exception as e:
                self.logger.error(f"请求处理异常: {e}")
                return False, {"error": f"请求处理异常: {e}"}

    async def get_data_by_model(self, request_url: str, model_name: str, content: str,
                                json_param: Dict[str, Any] = None) -> Tuple[bool, Any]:
        """基于模型发送请求，自动构建请求参数"""
        # 构建请求头
        merak_headers = {
            'Authorization': self.config.get_config_value('api_config', 'Authorization'),
            'Content-Type': 'application/json',  # 修正Content-Type
        }
        if self.current_ua_platform:
            merak_headers['sec-ch-ua-platform'] = self.current_ua_platform
        if self.current_user_agent:
            merak_headers['User-Agent'] = self.current_user_agent

        # 构建请求体
        base_data = {
            "model": model_name,
            "messages": [{"content": content, "role": "user"}],
            "temperature": 1.0,
            "top_p": 0.99,
            "n": 1,
            "stream": False,
            "stop": None,
            "max_tokens": 2048,
            "presence_penalty": 0.0,
            "frequency_penalty": 0.0
        }
        json_data = json_param or base_data
        if "messages" in json_data and content:
            json_data["messages"][0]["content"] = content

        self.logger.info(f"使用模型 {model_name} 处理内容: {content[:30]}...")
        return await self.get_data(request_url, json_data, merak_headers)

    async def get_chat(self, content: str) -> Tuple[bool, str]:
        """获取聊天模型的响应内容"""
        model_name = self.config.get_config_value('api_config', 'model_name')
        status, response_data = await self.get_data_by_model(self.request_url, model_name, content)
        if status and "choices" in response_data and response_data["choices"]:
            try:
                return status, response_data["choices"][0]["message"]["content"]
            except (KeyError, IndexError) as e:
                self.logger.error(f"聊天响应解析错误: {e}, 响应数据: {response_data}")
                return False, f"响应解析错误: {e}"
        else:
            error_msg = response_data.get("error", "未知错误") if isinstance(response_data, dict) else str(
                response_data)
            self.logger.error(f"聊天请求失败: {error_msg}")
            return status, error_msg

    def get_ChatOpenAI(self, temperature: float,
                             max_tokens: int = None,
                             streaming: bool = True,
                             callbacks: List[Callable] = [],
                             verbose: bool = True,
                             **kwargs: Any, ) -> ChatOpenAI:
        """
            定义了一个用于创建 ChatOpenAI 实例的函数 get_ChatOpenAI，并且在函数参数中指定了一些默认参数和可选参数。
            :param model_name:要使用的模型名称
            :param temperature:采样温度
            :param max_tokens:最大输入限制
            :param verbose:是否打印详细进程
            :param kwargs:
            :return: ChatOpenAI 实例
            """
        api_base_url = self.config.get_config_value('api_config', 'url')
        api_key = self.config.get_config_value('api_config', 'Authorization')

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36",
            "sec-ch-ua-platform": "Windows",
            "Content-Type": "application/json",
            "Authorization": f"{api_key}"
        }

        # 创建天璇大模型实例
        logging.basicConfig(level=logging.INFO)
        logger = logging.getLogger(__name__)

        # 移除所有可能冲突的参数
        conflict_params = ['max_tokens', 'max_completion_tokens', 'completion_tokens']
        kwargs_clean = {k: v for k, v in kwargs.items() if k not in conflict_params}

        if callbacks is None:
            callbacks = []
        
        # 构建模型参数
        model_params = {
            "model_name": "gpt-4o",
            "temperature": temperature,
            "streaming": streaming,
            "openai_api_base": api_base_url,
            "openai_api_key": api_key,
            "default_headers": headers,
            "callbacks": callbacks,
            "verbose": verbose,
            **kwargs_clean
        }

        # 根据错误信息，API 不支持同时设置 max_tokens 和 max_completion_tokens
        # ChatOpenAI 可能内部会自动添加 max_completion_tokens
        # 解决方案：不设置 max_tokens，让 API 使用默认值
        # 如果必须限制 token 数量，可能需要通过其他方式（如 prompt 限制）
        # 暂时注释掉 max_tokens 设置，避免参数冲突
        # if max_tokens is not None:
        #     model_params['max_tokens'] = max_tokens

        # 7. 创建模型实例
        try:
            model = ChatOpenAI(**model_params)
            logger.info(f"使用API基础地址: {api_base_url}")
            logger.info(f"使用模型: 天璇")
            logger.info(f"流式输出: {streaming}")
            logger.info(f"最大生成token数: {max_tokens if max_tokens else '默认值'}")
            return model
        except Exception as e:
            logger.error(f"创建ChatOpenAI实例失败: {str(e)}")
            raise  # 抛出异常便于排查

    async def get_embedding(self, content: str) -> Tuple[bool, np.ndarray]:
        """获取文本的嵌入向量（异步版本）"""
        model_name = self.config.get_config_value('erniebot', 'model_name')
        json_data = {"input": content, "model": model_name}
        status, response_data = await self.get_data_by_model(self.erniebot_url, model_name, content, json_data)
        if status and "data" in response_data and response_data["data"]:
            try:
                embedding = response_data["data"][0]["embedding"]
                return status, np.array(embedding, dtype=np.float32)
            except (KeyError, IndexError, ValueError) as e:
                self.logger.error(f"嵌入向量解析错误: {e}, 响应数据: {response_data}")
                return False, np.array([], dtype=np.float32)
        else:
            error_msg = response_data.get("error", "未知错误")
            self.logger.error(f"嵌入请求失败: {error_msg}")
            return status, np.array([], dtype=np.float32)


class ConfigLoader:
    """配置加载器"""

    def get_config_value(self, section: str, key: str) -> str:
        configs = {
            "api_config": {
                "url": "https://ipsapro.isoftstone.com/thor/v1",  # 移除 /chat/completions，ChatOpenAI 会自动添加
                "Authorization": "sk-Tp3FyE2GPNL6f9dmm1mYaKSeeUXUjYqWuDW1oaLOyQGYWV92",
                "Content-Type": "application/json",  # 修正Content-Type
                "model_name": "gpt-5.1",
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36",
                "sec-ch-ua-platform": "Windows"
            },
            "erniebot": {
                "url": "https://ipsapro.isoftstone.com/thor/v1/embeddings",
                "model_name": "Qwen3-Embedding-4B"
            }
        }
        return configs.get(section, {}).get(key, "")


# 使用示例
# if __name__ == "__main__":
#     config = ConfigLoader()
#     req = Requester(config)
#
#     # # 测试聊天功能
#     chat_content = "你好"
#     chat_status, chat_result = req.get_chat(chat_content)
#     print(f"聊天请求状态: {chat_status}")
#     print(f"聊天响应结果: {chat_result}")
#     print("-" * 50)

# 测试嵌入功能
# embedding_content = "自然语言处理是人工智能的重要分支"
# embedding_status, embedding_result = req.get_embedding(embedding_content)
# print(f"嵌入请求状态: {embedding_status}")
# print(f"嵌入向量形状: {embedding_result.shape}")
# print(f"嵌入向量示例: {embedding_result[:5]}...")

async def main():
    # 初始化配置（根据实际情况实现）
    config = ConfigLoader()
    client = Requester(config)

    # 调用异步方法
    chat_status, chat_response = await client.get_chat("你好，请介绍一下自己")
    print(f"聊天响应: {chat_response}")

    embed_status, embedding = await client.get_embedding("这是一段测试文本")
    print(f"嵌入向量形状: {embedding.shape}")


import requests

def chat_completion(prompt: str, timeout=60):
    """
    调用 Chat 接口（适配你提供的配置）
    :param prompt: 用户输入的问题
    :param timeout: 超时时间
    :return: 接口返回的回答文本
    """
    # 你提供的配置
    base_url = "https://ipsapro.isoftstone.com/thor/v1"
    api_key = "sk-Tp3FyE2GPNL6f9dmm1mYaKSeeUXUjYqWuDW1oaLOyQGYWV92"
    model_name = "gpt-4o"

    # 完整接口地址（自动拼接 chat/completions）
    url = f"{base_url}/chat/completions"

    # 请求头
    headers = {
        "Authorization": f"{api_key}",  # 标准 OpenAI 格式必须加 Bearer
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36",
        "sec-ch-ua-platform": "Windows"
    }

    # 请求体（标准 OpenAI chat 格式）
    data = {
        "model": model_name,
        "messages": [
            {"role": "user", "content": prompt}
        ],
        "temperature": 0  # 可调整
    }

    try:
        response = requests.post(url, json=data, headers=headers, timeout=timeout)
        response.raise_for_status()  # 抛出 HTTP 错误

        result = response.json()
        # 提取回答
        answer = result["choices"][0]["message"]["content"].strip()
        return answer

    except Exception as e:
        return f"请求失败：{str(e)}"


# ====================== 测试调用 ======================
if __name__ == "__main__":
    question = "你好，请简单介绍一下自己"
    res = chat_completion(question)
    print("回答：", res)
