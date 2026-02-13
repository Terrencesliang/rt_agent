<<<<<<< HEAD
import json
from langchain_core.messages import HumanMessage

from model.llm_model import Requester, ConfigLoader
from utils import extract_from_pdf, ask_deepseek


def build_person_analyse(text_chunk):
    return f"""
    [角色设定]
    你是一个专业简历解析助手，需要从 PDF 文档中提取结构化信息，并根据以下规则对候选人简历进行评分。

     [评分规则]
    1. **指标打分标准：**
       - **学历（满分 30 分）：**
         - 硕士：30 分 | 本科：25 分 | 大专及以下：0 分（特殊情况可调整）
       - **专业（满分 20 分）：**
         - 完全相关（计算机类）：20 分 | 部分相关（理工科）：15 分 | 弱相关（经管类等）：5 分 | 非相关：0 分
       - **工作年限（满分 20 分）：**
         - 5~10 年：20 分 | 3~5 年：15 分 | 1~3 年：10 分 | <1 年或>10 年：5 分 | >15 年：0 分
       - **技术平台年限（满分 30 分）：**
         - 5~10 年：30 分 | 3~5 年：25 分 | 1~3 年：20 分 | <1 年或>10 年：10 分 | >15 年：0 分
    2. **加减分项：**
       - 加分：大厂/华为项目经验（+5 分）、技术认证（+5 分）
       - 扣分：跳槽频繁（-10 分）、技术栈无关（-15 分）
    3. **指标权重与得分计算：**
    - 总分 = 学历得分 + 专业得分 + 工作年限得分 + 技术平台年限得分 + 加分项 - 扣分项
    - 总分满分不超过 100 分，所有得分需四舍五入取整。
    4. **分级标准：**
       - S 级（≥90 分）：优先安排面试
       - A 级（75~89 分）：推荐面试
       - B 级（60~74 分）：需补充技能评估
       - C 级（<60 分）：暂不匹配

    [输入文本]
    {text_chunk}

    [任务要求]
    1. 按指标逐项计算得分并说明理由。
    3. 学历得分（满分 30 分）, 专业得分（满分 20 分）, 工作年限得分（满分 20 分）, 技术平台年限得分（满分 30 分）, 超出满分分数算满分
    4. 总分 = 学历得分 + 专业得分 + 工作年限得分 + 技术平台年限得分 + 加分项 - 扣分项
       - 所有得分需四舍五入取整。
    5. 计算总分并确定匹配等级。
    6. 给出最终建议。
    7. 严格按照以下 JSON 格式输出：
    {{
        "point": {{
            "学历得分": [],
            "专业得分": [],
            "工作年限得分": [],
            "技术平台年限得分": [],
            "加分项": [],
            "扣分项": [],
            "总分": [],
            "匹配等级": [],
            "评分理由": [],
            "最终建议": []
        }}
    }}

    [注意事项]
    - 严格按照任务要求执行，确保 JSON 语法正确
    """


async def score_resume(pdf_path):
    pdf_text = extract_from_pdf(pdf_path)
    prompt = build_person_analyse(pdf_text)
    config = ConfigLoader()
    client = Requester(config)
    
    # 使用 get_ChatOpenAI 创建模型实例并调用
    try:
        model = client.get_ChatOpenAI(
            temperature=0,
            max_tokens=4096,
            streaming=False
        )
        # 使用 ainvoke 异步调用模型
        response = await model.ainvoke([HumanMessage(content=prompt)])
        # 从响应中提取内容
        response_text = response.content if hasattr(response, 'content') else str(response)
        if response_text is None:
            return None
        # data_json = response_text.split('</think>')[1].replace("```", "").replace('json', '').strip()
        data_json = response_text.replace('```json', '').strip().split('```')[0] #response_text.split('</think>')[1].replace("```", "").replace('json', '').strip()
        return json.loads(data_json)
    except Exception as e:
        print(f"调用大模型失败: {e}")
        return None
=======
import json

from utils import extract_from_pdf, ask_deepseek


def build_person_analyse(text_chunk):
    return f"""
    [角色设定]
    你是一个专业简历解析助手，需要从 PDF 文档中提取结构化信息，并根据以下规则对候选人简历进行评分。

     [评分规则]
    1. **指标打分标准：**
       - **学历（满分 30 分）：**
         - 硕士：30 分 | 本科：25 分 | 大专及以下：0 分（特殊情况可调整）
       - **专业（满分 20 分）：**
         - 完全相关（计算机类）：20 分 | 部分相关（理工科）：15 分 | 弱相关（经管类等）：5 分 | 非相关：0 分
       - **工作年限（满分 20 分）：**
         - 5~10 年：20 分 | 3~5 年：15 分 | 1~3 年：10 分 | <1 年或>10 年：5 分 | >15 年：0 分
       - **技术平台年限（满分 30 分）：**
         - 5~10 年：30 分 | 3~5 年：25 分 | 1~3 年：20 分 | <1 年或>10 年：10 分 | >15 年：0 分
    2. **加减分项：**
       - 加分：大厂/华为项目经验（+5 分）、技术认证（+5 分）
       - 扣分：跳槽频繁（-10 分）、技术栈无关（-15 分）
    3. **指标权重与得分计算：**
    - 总分 = 学历得分 + 专业得分 + 工作年限得分 + 技术平台年限得分 + 加分项 - 扣分项
    - 总分满分不超过 100 分，所有得分需四舍五入取整。
    4. **分级标准：**
       - S 级（≥90 分）：优先安排面试
       - A 级（75~89 分）：推荐面试
       - B 级（60~74 分）：需补充技能评估
       - C 级（<60 分）：暂不匹配

    [输入文本]
    {text_chunk}

    [任务要求]
    1. 按指标逐项计算得分并说明理由。
    3. 学历得分（满分 30 分）, 专业得分（满分 20 分）, 工作年限得分（满分 20 分）, 技术平台年限得分（满分 30 分）, 超出满分分数算满分
    4. 总分 = 学历得分 + 专业得分 + 工作年限得分 + 技术平台年限得分 + 加分项 - 扣分项
       - 所有得分需四舍五入取整。
    5. 计算总分并确定匹配等级。
    6. 给出最终建议。
    7. 严格按照以下 JSON 格式输出：
    {{
        "point": {{
            "学历得分": [],
            "专业得分": [],
            "工作年限得分": [],
            "技术平台年限得分": [],
            "加分项": [],
            "扣分项": [],
            "总分": [],
            "匹配等级": [],
            "评分理由": [],
            "最终建议": []
        }}
    }}

    [注意事项]
    - 严格按照任务要求执行，确保 JSON 语法正确
    """


def score_resume(pdf_path):
    pdf_text = extract_from_pdf(pdf_path)
    prompt = build_person_analyse(pdf_text)
    response = ask_deepseek(prompt)
    if response is None:
        return None
    # data_json = response.split('</think>')[1].replace("```", "").replace('json', '').strip()
    data_json = response.replace('```json', '').strip().split('```')[0] #response.split('</think>')[1].replace("```", "").replace('json', '').strip()
    return json.loads(data_json)
>>>>>>> ba8f7ed2d439d0aeac02645bc4ff4958a15ae411
