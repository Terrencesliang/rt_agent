import pandas as pd
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

from resume_parser import parse_resume
from resume_scorer import score_resume
from salary_predictor import predict_salary

path = "../runtime/张华_简历.pdf"


def test_parse_resume():
    result = parse_resume(path)
    print(type(result), result)  # {'entities': {'姓名': '张三', '性别': '男', '学历': '本科', '毕业专业': '计算机科学与技术', '毕业时间': '', '求职意向': 'Android 高级工程师', '工作年限': '5年以上', '是否做过华为项目': '否', '技能特长': 'VUE'}}


def test_score_resume():
    score = score_resume(path)
    print(type(score), score) # <class 'dict'> {'point': {'学历得分': 25, '专业得分': 5, '工作年限得分': 10, '技术平台年限得分': 10, '加分项': [], '扣分项': [], '总分': 14, '匹配等级': 'C 级', '评分理由': '学历为本科，专业领域不明确，工作经验4年，技术平台年限未明确。', '最终建议': '暂不匹配'}}



def test_predict_salary():
    data = {'姓名': '张三', '性别': '男', '学历': '本科', '毕业专业': '计算机科学与技术', '毕业时间': '', '求职意向': 'Android 高级工程师', '工作年限': '5年以上', '是否做过华为项目': '否', '技能特长': 'VUE'}
    data_ = dict()
    for k, v in data.items():
        data_[k] = [v]
    df = pd.DataFrame(data_)
    try:
        res = predict_salary(df)
        print(type(res), res)
    except Exception as ex:
        import traceback
        print(traceback.format_exc())


