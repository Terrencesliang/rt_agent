<<<<<<< HEAD
import json
import re
from langchain_core.messages import HumanMessage

from model.llm_model import Requester, ConfigLoader
from utils import extract_from_pdf, ask_deepseek


def build_parser_prompt(text_chunk):
    return f"""
    [角色设定]
    你是一个专业简历解析助手，需严格按规则从简历提取结构化信息并生成 json。请遵循：

    **角色与任务**
    - 角色：专业简历解析助手
    - 输入：{text_chunk}
    - 输出：包含 9 个字段的标准 json

    **提取规则**
    1. 字段列表：
        - 姓名：从"姓名""个人资料"等标题下提取
        - 性别：仅允许"男""女"或 null
        - 学历：选项为专科/本科/硕士/博士
        - 求职意向：从"求职意向""目标职位"提取
        - 毕业时间：提取简历中的毕业时间（格式为 YYYY.MM - DD 或 YYYY.MM）
            步骤一：首先查找简历中明确提到的毕业年份和月份。这通常位于教育背景部分，紧随专业名称之后。
            步骤二：如果简历中只提供了毕业年份而未提及月份，请记录该年份，并在备注中说明“月份未提供”。
            步骤三：如果简历中未直接列出毕业时间，但提供了入学年份和学制信息（如“20XX 年入学，学制 4 年”），
            请通过计算得出预计的毕业年份，并在备注中说明“基于入学年份和学制推算”。
            步骤四：如果简历中未提供任何与毕业时间直接相关的信息，但可以通过其他线索（如工作经历的开始时间、证书获取时间等）
            间接推断，请进行合理估算并记录，同时在备注中明确指出“信息缺失，基于其他线索推断”。（格式为 YYYY.MM - DD 或 YYYY.MM）
        - 毕业专业：提取简历中的毕业专业（如计算机科学与技术、数据科学与大数据技术）。
        - 工作年限：提取简历中的工作年限（如 1~3 年、5 年以上）
            步骤一：首先查找简历中明确提到的任何与工作经验相关的时间段（如“20XX 年 XX 月至 20XX 年 XX 月，在某公司担任 XX 职位”）。
            步骤二：计算这些时间段的总长度，得出应聘者在其相关领域或行业的工作经验年数。注意，如果某段工作经历未明确结束日期但仍在持续，
            可以基于开始日期和当前日期（或简历提交日期）进行估算。
            步骤三：如果简历中未明确列出所有工作经历的时间段，但提供了总的工作年数或类似的描述（如“拥有超过 5 年的 XX 行业经验”），
            请直接记录该信息。
            步骤四：如果简历中既未列出具体时间段也未提供总年数，但可以通过其他信息（如职位晋升历史、项目经验等）间接推断，请进行合理估算并记录。
            注意：在任何情况下，都应尽可能确保提取的工作年限信息基于简历中的明确或可推断信息。
        - 华为项目年限：提取简历中在华为项目的年限，若无华为项目，则返回无
        - 技能特长：提取简历中的关键四个项目技术栈(如python，java），每个技术栈不多于6个字。
    2. 容错处理：
        - 若时间格式错误（如"2023 年 6 月"）-> 转换为"2023 - 06"
        - 若求职意向缺失-> 从工作经历中推断->（"曾担任前端工程师"-> 推断为前端工程师）
        - 工作年限计算：如出现至今的字段，则用今年的时间减去第一次开始工作的时间
    2. 输出要求：
    1. 禁止添加未请求的字段
    2. 严格按照以下 JSON 格式输出：
    {{
        "entities": {{
            "姓名": "",
            "性别": "",
            "学历": "",
            "毕业专业": "",
            "毕业时间": "",
            "求职意向": "",
            "工作年限": "",
            "华为项目年限": "",
            "技能特长": ""
        }},
    }}
    """


async def parse_resume(pdf_path):
    """
    调用大模型解析简历，并尽可能鲁棒地从回复中提取 JSON。
    兼容以下几种返回格式：
    - 纯 JSON
    - 带 ```json ``` 代码块
    - 前面有思考过程（如 <think> ... </think>）后跟 JSON
    """
    pdf_text = extract_from_pdf(pdf_path)
    prompt = build_parser_prompt(pdf_text)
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
        raw = response.content if hasattr(response, 'content') else str(response)
    except Exception as e:
        print(f"调用大模型失败: {e}")
        # 兜底返回空结构，避免后续流程直接崩溃
        empty_entities = {
            "姓名": "",
            "性别": "",
            "学历": "",
            "毕业专业": "",
            "毕业时间": "",
            "求职意向": "",
            "工作年限": "",
            "华为项目年限": "",
            "技能特长": "",
        }
        return {"entities": empty_entities}
    print(raw)

    # 1. 去掉 <think>...</think> 这样的思考内容
    cleaned = re.sub(r"<think>.*?</think>", "", raw, flags=re.S)

    # 2. 如果有 ``` 代码块，优先从代码块中取 JSON
    json_candidate = cleaned
    if "```" in cleaned:
        parts = cleaned.split("```")
        # 代码块一般在奇数索引位置
        for i in range(1, len(parts), 2):
            block = parts[i]
            block = block.replace("json", "", 1).strip()
            if "{" in block and "}" in block:
                json_candidate = block
                break

    # 3. 截取第一个 '{' 到最后一个 '}' 之间的内容
    start = json_candidate.find("{")
    end = json_candidate.rfind("}")
    if start != -1 and end != -1 and end > start:
        json_candidate = json_candidate[start : end + 1]

    json_candidate = json_candidate.strip()

    # 4. 尝试解析 JSON，失败则返回兜底结构
    try:
        data = json.loads(json_candidate)
    except json.JSONDecodeError as e:
        print("解析简历 JSON 失败，将返回空结构。错误：", e, "\n原始片段：", json_candidate[:300])
        empty_entities = {
            "姓名": "",
            "性别": "",
            "学历": "",
            "毕业专业": "",
            "毕业时间": "",
            "求职意向": "",
            "工作年限": "",
            "华为项目年限": "",
            "技能特长": "",
        }
        return {"entities": empty_entities}

    # 5. 确保 entities 字段存在且字段齐全
    entities = data.get("entities") or {}
    defaults = {
        "姓名": "",
        "性别": "",
        "学历": "",
        "毕业专业": "",
        "毕业时间": "",
        "求职意向": "",
        "工作年限": "",
        "华为项目年限": "",
        "技能特长": "",
    }
    for k, v in defaults.items():
        entities.setdefault(k, v)

    return {"entities": entities}
=======
import json

from utils import extract_from_pdf, ask_deepseek


def build_parser_prompt(text_chunk):
    return f"""
    [角色设定]
    你是一个专业简历解析助手，需严格按规则从简历提取结构化信息并生成 json。请遵循：

    **角色与任务**
    - 角色：专业简历解析助手
    - 输入：{text_chunk}
    - 输出：包含 9 个字段的标准 json

    **提取规则**
    1. 字段列表：
        - 姓名：从"姓名""个人资料"等标题下提取
        - 性别：仅允许"男""女"或 null
        - 学历：选项为专科/本科/硕士/博士
        - 求职意向：从"求职意向""目标职位"提取
        - 毕业时间：提取简历中的毕业时间（格式为 YYYY.MM - DD 或 YYYY.MM）
            步骤一：首先查找简历中明确提到的毕业年份和月份。这通常位于教育背景部分，紧随专业名称之后。
            步骤二：如果简历中只提供了毕业年份而未提及月份，请记录该年份，并在备注中说明“月份未提供”。
            步骤三：如果简历中未直接列出毕业时间，但提供了入学年份和学制信息（如“20XX 年入学，学制 4 年”），
            请通过计算得出预计的毕业年份，并在备注中说明“基于入学年份和学制推算”。
            步骤四：如果简历中未提供任何与毕业时间直接相关的信息，但可以通过其他线索（如工作经历的开始时间、证书获取时间等）
            间接推断，请进行合理估算并记录，同时在备注中明确指出“信息缺失，基于其他线索推断”。（格式为 YYYY.MM - DD 或 YYYY.MM）
        - 毕业专业：提取简历中的毕业专业（如计算机科学与技术、数据科学与大数据技术）。
        - 工作年限：提取简历中的工作年限（如 1~3 年、5 年以上）
            步骤一：首先查找简历中明确提到的任何与工作经验相关的时间段（如“20XX 年 XX 月至 20XX 年 XX 月，在某公司担任 XX 职位”）。
            步骤二：计算这些时间段的总长度，得出应聘者在其相关领域或行业的工作经验年数。注意，如果某段工作经历未明确结束日期但仍在持续，
            可以基于开始日期和当前日期（或简历提交日期）进行估算。
            步骤三：如果简历中未明确列出所有工作经历的时间段，但提供了总的工作年数或类似的描述（如“拥有超过 5 年的 XX 行业经验”），
            请直接记录该信息。
            步骤四：如果简历中既未列出具体时间段也未提供总年数，但可以通过其他信息（如职位晋升历史、项目经验等）间接推断，请进行合理估算并记录。
            注意：在任何情况下，都应尽可能确保提取的工作年限信息基于简历中的明确或可推断信息。
        - 华为项目年限：提取简历中在华为项目的年限，若无华为项目，则返回无
        - 技能特长：提取简历中的关键四个项目技术栈(如python，java），每个技术栈不多于6个字。
    2. 容错处理：
        - 若时间格式错误（如"2023 年 6 月"）-> 转换为"2023 - 06"
        - 若求职意向缺失-> 从工作经历中推断->（"曾担任前端工程师"-> 推断为前端工程师）
        - 工作年限计算：如出现至今的字段，则用今年的时间减去第一次开始工作的时间
    2. 输出要求：
    1. 禁止添加未请求的字段
    2. 严格按照以下 JSON 格式输出：
    {{
        "entities": {{
            "姓名": "",
            "性别": "",
            "学历": "",
            "毕业专业": "",
            "毕业时间": "",
            "求职意向": "",
            "工作年限": "",
            "华为项目年限": "",
            "技能特长": ""
        }},
    }}
    """


def parse_resume(pdf_path):
    pdf_text = extract_from_pdf(pdf_path)
    prompt = build_parser_prompt(pdf_text)
    response = ask_deepseek(prompt)
    if response is None:
        return None
    # data_json = response.split('</think>')[1].replace("```", "").replace('json', '').strip()
    data_json = response.replace('```json', '').strip().split('```')[0] #response.split('</think>')[1].replace("```", "").replace('json', '').strip()
    return json.loads(data_json)
>>>>>>> ba8f7ed2d439d0aeac02645bc4ff4958a15ae411
