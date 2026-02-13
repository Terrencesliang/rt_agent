<<<<<<< HEAD
import logging
import sys

import PyPDF2
import requests
import os
from openai import OpenAI

API_URL = "http://localhost:11434/api/generate"  # Ollama API 端点

parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(parent_dir)
# from train_model.salary_prediction import preprocess_data, predict_salary, load

client = OpenAI(
    api_key='sk-d0824a67fc284d8191180c263a9e0d6c',
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1"
)


# 修改导入语句
def extract_from_pdf(pdf_path):
    """提取 PDF 文本内容"""
    text = ""
    with open(pdf_path, "rb") as file:
        reader = PyPDF2.PdfReader(file)
        for page in reader.pages:
            text += page.extract_text()
    return text


def ask_deepseek(prompt, model="deepseek-r1", temperature=0):
    try:
        completion = client.chat.completions.create(
            model=model,
            messages=[
                {'role': 'user', 'content': prompt}
            ],
            temperature=temperature
        )
        # 这里假设模型输出结构有reasoning_content和content字段，
        # 若实际结构不同，需要调整获取方式
        result = completion.choices[0].message
        return result.content
    except Exception as e:
        logging.error(f"API调用失败：{str(e)}")
        return None
=======
import logging
import sys

import PyPDF2
import requests
import os
from openai import OpenAI

API_URL = "http://localhost:11434/api/generate"  # Ollama API 端点

parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(parent_dir)
# from train_model.salary_prediction import preprocess_data, predict_salary, load

client = OpenAI(
    api_key='sk-d0824a67fc284d8191180c263a9e0d6c',
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1"
)


# 修改导入语句
def extract_from_pdf(pdf_path):
    """提取 PDF 文本内容"""
    text = ""
    with open(pdf_path, "rb") as file:
        reader = PyPDF2.PdfReader(file)
        for page in reader.pages:
            text += page.extract_text()
    return text


def ask_deepseek(prompt, model="deepseek-r1", temperature=0):
    try:
        completion = client.chat.completions.create(
            model=model,
            messages=[
                {'role': 'user', 'content': prompt}
            ],
            temperature=temperature
        )
        # 这里假设模型输出结构有reasoning_content和content字段，
        # 若实际结构不同，需要调整获取方式
        result = completion.choices[0].message
        return result.content
    except Exception as e:
        logging.error(f"API调用失败：{str(e)}")
        return None
>>>>>>> ba8f7ed2d439d0aeac02645bc4ff4958a15ae411
