import os
from configs import (
    KB_ROOT_PATH,
    CHUNK_SIZE,
    OVERLAP_SIZE,
    ZH_TITLE_ENHANCE,
    logger,
    log_verbose,
    text_splitter_dict,
    TEXT_SPLITTER_NAME,
)
import importlib
import langchain.document_loaders
from langchain.docstore.document import Document
from langchain.text_splitter import TextSplitter
from pathlib import Path
import json
from typing import List, Union, Dict, Tuple, Generator, Literal
from model.llm_model import logger, ConfigLoader
from server.utils import detect_device
from text_splitter import zh_title_enhance as func_zh_title_enhance
LOADER_DICT = {
    "UnstructuredMarkdownLoader": ['.md'],
    "JSONLoader": [".json"],
    "JSONLinesLoader": [".jsonl"],
    "UnstructuredLightPipeline": [".pdf"],
}

SUPPORTED_EXTS = [ext for sublist in LOADER_DICT.values() for ext in sublist]


def get_kb_path(knowledge_base_name: str):
    return os.path.join(KB_ROOT_PATH, knowledge_base_name)


def get_vs_path(knowledge_base_name: str, vector_name: str):
    return os.path.join(get_kb_path(knowledge_base_name), "vector_store", vector_name)


def embedding_device(device: str = None) -> Literal["cuda", "mps", "cpu"]:
    device = "auto"
    if device not in ["cuda", "mps", "cpu"]:
        device = detect_device()
    return device
def get_LoaderClass(file_extension):
    for LoaderClass, extensions in LOADER_DICT.items():
        if file_extension in extensions:
            return LoaderClass


def get_loader(loader_name: str, file_path: str, loader_kwargs: Dict = None):
    '''
    根据 loader_name 和文件路径或内容返回文档加载器。

    参数：
    loader_name (str): 加载器名称。
    file_path (str): 文件路径。
    loader_kwargs (Dict): 加载器的额外参数。

    返回：
    loader: 文档加载器实例。
    '''
    loader_kwargs = loader_kwargs or {}
    try:
        # 根据 loader_name 导入相应的文档加载器模块， 这是使用 自定义的，优先 ！
        if loader_name in ["UnstructuredLightPipeline"]:
            document_loaders_module = importlib.import_module('document_loaders')
        else:
            document_loaders_module = importlib.import_module('langchain_community.document_loaders')
        DocumentLoader = getattr(document_loaders_module, loader_name)

    except Exception as e:
        # 如果加载器导入失败，记录错误日志并使用默认的 UnstructuredFileLoader
        msg = f"为文件{file_path}查找加载器{loader_name}时出错：{e}"
        logger.error(f'{e.__class__.__name__}: {msg}',
                     exc_info=e if log_verbose else None)
        document_loaders_module = importlib.import_module('langchain_community.document_loaders')
        DocumentLoader = getattr(document_loaders_module, "UnstructuredFileLoader")

    loader = DocumentLoader(file_path, **loader_kwargs)
    return loader


def get_doc_path(knowledge_base_name: str):
    return os.path.join(get_kb_path(knowledge_base_name), "content")


def get_file_path(knowledge_base_name: str, doc_name: str):
    doc_path = Path(get_doc_path(knowledge_base_name)).resolve()
    file_path = (doc_path / doc_name).resolve()
    if str(file_path).startswith(str(doc_path)):
        return str(file_path)


def make_text_splitter(
        splitter_name: str = TEXT_SPLITTER_NAME,
        chunk_size: int = CHUNK_SIZE,
        chunk_overlap: int = OVERLAP_SIZE,
        llm_model: str = None,
):
    """
    根据参数获取特定的分词器
    根据本地API设置进行修改，使用ConfigLoader获取配置
    """
    splitter_name = splitter_name or "SpacyTextSplitter"
    try:
        if splitter_name == "MarkdownHeaderTextSplitter":  # MarkdownHeaderTextSplitter特殊判定
            headers_to_split_on = text_splitter_dict[splitter_name]['headers_to_split_on']
            text_splitter = langchain.text_splitter.MarkdownHeaderTextSplitter(
                headers_to_split_on=headers_to_split_on)
        else:

            try:  ## 优先使用用户自定义的text_splitter
                text_splitter_module = importlib.import_module('text_splitter')
                TextSplitter = getattr(text_splitter_module, splitter_name)
            except:  ## 否则使用langchain的text_splitter
                text_splitter_module = importlib.import_module('langchain.text_splitter')
                TextSplitter = getattr(text_splitter_module, splitter_name)

            if text_splitter_dict[splitter_name]["source"] == "tiktoken":  ## 从tiktoken加载
                try:
                    text_splitter = TextSplitter.from_tiktoken_encoder(
                        encoding_name=text_splitter_dict[splitter_name]["tokenizer_name_or_path"],
                        pipeline="zh_core_web_sm",
                        chunk_size=chunk_size,
                        chunk_overlap=chunk_overlap
                    )
                except:
                    text_splitter = TextSplitter.from_tiktoken_encoder(
                        encoding_name=text_splitter_dict[splitter_name]["tokenizer_name_or_path"],
                        chunk_size=chunk_size,
                        chunk_overlap=chunk_overlap
                    )
            elif text_splitter_dict[splitter_name]["source"] == "huggingface":  ## 从huggingface加载
                # 根据本地API设置，如果tokenizer_name_or_path为空，使用默认的中文tokenizer
                if text_splitter_dict[splitter_name]["tokenizer_name_or_path"] == "":
                    # 使用本地配置获取模型信息，如果没有配置则使用默认值
                    try:
                        config = ConfigLoader()
                        model_name = config.get_config_value('api_config', 'model_name')
                        # 如果模型名称包含中文相关关键词，使用中文tokenizer
                        if model_name and ('chinese' in model_name.lower() or 'zh' in model_name.lower()):
                            text_splitter_dict[splitter_name]["tokenizer_name_or_path"] = "bert-base-chinese"
                        else:
                            # 默认使用gpt2作为fallback
                            text_splitter_dict[splitter_name]["tokenizer_name_or_path"] = "gpt2"
                    except Exception as e:
                        logger.warning(f"获取本地配置失败，使用默认tokenizer: {e}")
                        text_splitter_dict[splitter_name]["tokenizer_name_or_path"] = "gpt2"

                if text_splitter_dict[splitter_name]["tokenizer_name_or_path"] == "gpt2":
                    from transformers import GPT2TokenizerFast
                    from langchain.text_splitter import CharacterTextSplitter
                    tokenizer = GPT2TokenizerFast.from_pretrained("gpt2")
                else:  ## 字符长度加载
                    from transformers import AutoTokenizer
                    tokenizer = AutoTokenizer.from_pretrained(
                        text_splitter_dict[splitter_name]["tokenizer_name_or_path"],
                        trust_remote_code=True)
                text_splitter = TextSplitter.from_huggingface_tokenizer(
                    tokenizer=tokenizer,
                    chunk_size=chunk_size,
                    chunk_overlap=chunk_overlap
                )
            else:
                try:
                    text_splitter = TextSplitter(
                        pipeline="zh_core_web_sm",
                        chunk_size=chunk_size,
                        chunk_overlap=chunk_overlap
                    )
                except:
                    text_splitter = TextSplitter(
                        chunk_size=chunk_size,
                        chunk_overlap=chunk_overlap
                    )
    except Exception as e:
        logger.error(f"创建text_splitter失败: {e}", exc_info=True)
        # 使用默认的RecursiveCharacterTextSplitter作为fallback
        text_splitter_module = importlib.import_module('langchain.text_splitter')
        TextSplitter = getattr(text_splitter_module, "RecursiveCharacterTextSplitter")
        text_splitter = TextSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)

    # If you use SpacyTextSplitter you can use GPU to do split likes Issue #1287
    # text_splitter._tokenizer.max_length = 37016792
    # text_splitter._tokenizer.prefer_gpu()
    return text_splitter

def list_kbs_from_folder():
    return [f for f in os.listdir(KB_ROOT_PATH)
            if os.path.isdir(os.path.join(KB_ROOT_PATH, f))]


def list_files_from_folder(kb_name: str):
    doc_path = get_doc_path(kb_name)
    result = []

    def is_skiped_path(path: str):
        tail = os.path.basename(path).lower()
        for x in ["temp", "tmp", ".", "~$"]:
            if tail.startswith(x):
                return True
        return False

    def process_entry(entry):
        if is_skiped_path(entry.path):
            return

        if entry.is_symlink():
            target_path = os.path.realpath(entry.path)
            with os.scandir(target_path) as target_it:
                for target_entry in target_it:
                    process_entry(target_entry)
        elif entry.is_file():
            file_path = (Path(os.path.relpath(entry.path, doc_path)).as_posix())  # 路径统一为 posix 格式
            result.append(file_path)
        elif entry.is_dir():
            with os.scandir(entry.path) as it:
                for sub_entry in it:
                    process_entry(sub_entry)

    with os.scandir(doc_path) as it:
        for entry in it:
            process_entry(entry)

    return result
class KnowledgeFile:
    def __init__(self,
                 filename: str,
                 knowledge_base_name: str,
                 loader_kwargs: Dict = {}
                 ):
        self.kb_name = knowledge_base_name
        self.filename = filename
        self.doc_path = get_doc_path(self.kb_name)
        self.text_splitter_name = TEXT_SPLITTER_NAME
        self.loader_kwargs = loader_kwargs or {}
        self.filepath = get_file_path(self.kb_name, self.filename)
        self.docs = None
        self.splited_docs = None
        self.ext = os.path.splitext(filename)[-1].lower()
        if self.ext not in SUPPORTED_EXTS:
            raise ValueError(f"暂未支持的文件格式 {self.ext}")
        self.document_loader_name = get_LoaderClass(self.ext)

    def file2docs(self, refresh: bool = False):
        if self.docs is None or refresh:
            loader_name = self.document_loader_name
            if loader_name == "UnstructuredLightPipeline":
                from document_loaders.pdfloader import UnstructuredLightPipeline
                loader = UnstructuredLightPipeline()
                # 注意：我们自定义的 pipeline 需要异步运行
                import asyncio
                try:
                    # 获取或创建事件循环
                    loop = asyncio.get_event_loop()
                except RuntimeError as e:
                    if "There is no current event loop in thread" in str(e):
                        loop = asyncio.new_event_loop()
                        asyncio.set_event_loop(loop)
                    else:
                        raise
                self.docs == loop.run_until_complete(loader.run_pipeline(self.filepath))
            else:
                loader = get_loader(self.document_loader_name, self.filepath, self.loader_kwargs)
                self.docs = loader.load()
        return self.docs

    def docs2texts(
            self,
            docs: List[Document] = None,
            zh_title_enhance: bool = ZH_TITLE_ENHANCE,
            refresh: bool = False,
            chunk_size: int = CHUNK_SIZE,
            chunk_overlap: int = OVERLAP_SIZE,
            text_splitter: TextSplitter = None,
    ):
        docs = docs or self.file2docs(refresh=refresh)
        if not docs:
            return []
        if self.ext not in [".csv"]:
            if text_splitter is None:
                text_splitter = make_text_splitter(splitter_name=self.text_splitter_name, chunk_size=chunk_size,
                                                   chunk_overlap=chunk_overlap)
            if self.text_splitter_name == "MarkdownHeaderTextSplitter":
                docs = text_splitter.split_text(docs[0].page_content)
            else:
                docs = text_splitter.split_documents(docs)

        if not docs:
            return []

        print(f"文档切分示例：{docs[0]}")
        if zh_title_enhance:
            docs = func_zh_title_enhance(docs)
        self.splited_docs = docs
        return self.splited_docs

    def file2text(
            self,
            zh_title_enhance: bool = ZH_TITLE_ENHANCE,
            refresh: bool = False,
            chunk_size: int = CHUNK_SIZE,
            chunk_overlap: int = OVERLAP_SIZE,
            text_splitter: TextSplitter = None,
    ):
        if self.splited_docs is None or refresh:
            docs = self.file2docs()

            self.splited_docs = self.docs2texts(docs=docs,
                                                zh_title_enhance=zh_title_enhance,
                                                refresh=refresh,
                                                chunk_size=chunk_size,
                                                chunk_overlap=chunk_overlap,
                                                text_splitter=text_splitter)
        return self.splited_docs

    def file_exist(self):
        return os.path.isfile(self.filepath)

    def get_mtime(self):
        return os.path.getmtime(self.filepath)

    def get_size(self):
        return os.path.getsize(self.filepath)
