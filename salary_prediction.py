<<<<<<< HEAD
import pandas as pd
import numpy as np
import re
from sklearn.preprocessing import OneHotEncoder
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import MinMaxScaler
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.ensemble import RandomForestRegressor
from joblib import dump, load


# 将表格中的8千 - 1万转化为[8000,10000]
def convert_salary_range(s):
    main_part = s.split('·')[0]
    parts = main_part.split('-')
    if len(parts) != 2:
        raise ValueError(f"错误")

    def parse_part(part):
        match = re.match(r'^([\d.]+)\s*(千|万)$', part.strip())
        if not match:
            raise ValueError(f"格式错误")
        num_str, unit = match.groups()
        num = float(num_str)
        if unit == '千':
            return int(num * 1000)
        elif unit == '万':
            return int(num * 10000)
        else:
            raise ValueError(f"格式错误")

    start = parse_part(parts[0])
    end = parse_part(parts[1])
    return [start, end]


# 将表格中的经验年限转为最大年，如3 - 5年转为5年
def extract_min_year(s):
    num_str = s.split('年')[0].strip()
    if len(num_str) == len(s):
        return 0
    parts = num_str.split('-')
    if len(parts) == 1:
        return int(parts[0])
    max_num = max(int(parts[0]), int(parts[1]))
    return max_num


def preprocess_data(new_data, job_type_encoder, school_encoder, vectorizer, max_experience):
    # 对新的数据进行编码和归一化
    position_onehot = job_type_encoder.transform(new_data[['职位名称']]).toarray()
    school_onehot = school_encoder.transform(new_data[['学历要求']]).toarray()
    experience_normalized = new_data['经验要求'] / max_experience
    skills_padded = vectorizer.transform(new_data['标签'])

    # 拼接特征
    X_new = np.hstack((school_onehot, position_onehot,
                       experience_normalized.values.reshape(-1, 1), skills_padded.toarray()))

    return X_new


def predict_salary(X_new, model):
    predictions = model.predict(X_new)
    return predictions


if __name__ == '__main__':
    data = pd.read_csv(r'E:\ZLSpider-master\salary.csv', encoding='gbk')
    data = data[data['薪酬'] != '面议']
    data['薪酬'] = data['薪酬'].apply(convert_salary_range)
    data['经验要求'] = data['经验要求'].apply(lambda x: extract_min_year(x))
    data['职位名称'] = data['职位名称'].apply(lambda x: x.split('（')[0])
    data['职位名称'] = data['职位名称'].apply(lambda x: x.split('(')[0])

    job_type_encoder = OneHotEncoder()
    school_encoder = OneHotEncoder()

    school_onehot = school_encoder.fit_transform(data[['学历要求']]).toarray()
    position_onehot = job_type_encoder.fit_transform(data[['职位名称']]).toarray()

    max_experience = data['经验要求'].max()
    experience_normalized = data['经验要求'] / max_experience

    print("Position onehot shape:", position_onehot.shape)

    # 获取岗位标签
    position_labels = job_type_encoder.categories_[0]

    vectorizer = TfidfVectorizer()
    data['标签'] = data['标签'].apply(lambda x: ' '.join(x.split('|')))
    # 使用Tfidf将文本转化为向量
    skills_padded = vectorizer.fit_transform(data['标签'])

    data['salary_data'] = data['薪酬']
    salay = np.array([i for i in data['salary_data'].to_list()])

    X = np.hstack((school_onehot, position_onehot, experience_normalized.values.reshape(-1, 1),
                   skills_padded.toarray()))
    y = salay

    # 分割数据集
    X_train, X_val, y_train, y_val = train_test_split(X, y, test_size=0.2, random_state=42)

    RFM = RandomForestRegressor(n_estimators=100, random_state=1)
    RFM.fit(X_train, y_train)

    # 保存模型和编码器
    dump(RFM, 'salary_prediction_model.joblib')
    dump(job_type_encoder, 'job_type_encoder.joblib')
    dump(school_encoder, 'school_encoder.joblib')
    dump(vectorizer, 'vectorizer.joblib')

    # 保存最大经验值
    np.save('max_experience.npy', max_experience)

    test_data = pd.DataFrame({
        '学历要求': ['本科', '硕士', '本科', '硕士', '大专'],
        '经验要求': [5, 3, 2, 4, 2],
        '职位名称': ['前端开发', '数据分析师', '软件工程师', 'python开发', 'java开发工程师'],
        '标签': ['html, css, 用户界面设计, js', 'python, Excel, pandas, 审计',
                 '编程, 软件开发, 数据结构, 算法', '数据挖掘, 统计分析, 机器学习, 数据可视化',
                 'java, sql, springboot, redis', ]
    })

    # 加载模型和编码器
    loaded_model = load('salary_prediction_model.joblib')
    loaded_job_type_encoder = load('job_type_encoder.joblib')
    loaded_school_encoder = load('school_encoder.joblib')
    loaded_vectorizer = load('vectorizer.joblib')
    loaded_max_experience = np.load('max_experience.npy')

    X_new = preprocess_data(test_data, loaded_job_type_encoder, loaded_school_encoder, loaded_vectorizer,
                            loaded_max_experience)
    predictions = predict_salary(X_new, loaded_model)
    print("预测薪资:", predictions)
=======
import pandas as pd
import numpy as np
import re
from sklearn.preprocessing import OneHotEncoder
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import MinMaxScaler
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.ensemble import RandomForestRegressor
from joblib import dump, load


# 将表格中的8千 - 1万转化为[8000,10000]
def convert_salary_range(s):
    main_part = s.split('·')[0]
    parts = main_part.split('-')
    if len(parts) != 2:
        raise ValueError(f"错误")

    def parse_part(part):
        match = re.match(r'^([\d.]+)\s*(千|万)$', part.strip())
        if not match:
            raise ValueError(f"格式错误")
        num_str, unit = match.groups()
        num = float(num_str)
        if unit == '千':
            return int(num * 1000)
        elif unit == '万':
            return int(num * 10000)
        else:
            raise ValueError(f"格式错误")

    start = parse_part(parts[0])
    end = parse_part(parts[1])
    return [start, end]


# 将表格中的经验年限转为最大年，如3 - 5年转为5年
def extract_min_year(s):
    num_str = s.split('年')[0].strip()
    if len(num_str) == len(s):
        return 0
    parts = num_str.split('-')
    if len(parts) == 1:
        return int(parts[0])
    max_num = max(int(parts[0]), int(parts[1]))
    return max_num


def preprocess_data(new_data, job_type_encoder, school_encoder, vectorizer, max_experience):
    # 对新的数据进行编码和归一化
    position_onehot = job_type_encoder.transform(new_data[['职位名称']]).toarray()
    school_onehot = school_encoder.transform(new_data[['学历要求']]).toarray()
    experience_normalized = new_data['经验要求'] / max_experience
    skills_padded = vectorizer.transform(new_data['标签'])

    # 拼接特征
    X_new = np.hstack((school_onehot, position_onehot,
                       experience_normalized.values.reshape(-1, 1), skills_padded.toarray()))

    return X_new


def predict_salary(X_new, model):
    predictions = model.predict(X_new)
    return predictions


if __name__ == '__main__':
    data = pd.read_csv(r'E:\ZLSpider-master\salary.csv', encoding='gbk')
    data = data[data['薪酬'] != '面议']
    data['薪酬'] = data['薪酬'].apply(convert_salary_range)
    data['经验要求'] = data['经验要求'].apply(lambda x: extract_min_year(x))
    data['职位名称'] = data['职位名称'].apply(lambda x: x.split('（')[0])
    data['职位名称'] = data['职位名称'].apply(lambda x: x.split('(')[0])

    job_type_encoder = OneHotEncoder()
    school_encoder = OneHotEncoder()

    school_onehot = school_encoder.fit_transform(data[['学历要求']]).toarray()
    position_onehot = job_type_encoder.fit_transform(data[['职位名称']]).toarray()

    max_experience = data['经验要求'].max()
    experience_normalized = data['经验要求'] / max_experience

    print("Position onehot shape:", position_onehot.shape)

    # 获取岗位标签
    position_labels = job_type_encoder.categories_[0]

    vectorizer = TfidfVectorizer()
    data['标签'] = data['标签'].apply(lambda x: ' '.join(x.split('|')))
    # 使用Tfidf将文本转化为向量
    skills_padded = vectorizer.fit_transform(data['标签'])

    data['salary_data'] = data['薪酬']
    salay = np.array([i for i in data['salary_data'].to_list()])

    X = np.hstack((school_onehot, position_onehot, experience_normalized.values.reshape(-1, 1),
                   skills_padded.toarray()))
    y = salay

    # 分割数据集
    X_train, X_val, y_train, y_val = train_test_split(X, y, test_size=0.2, random_state=42)

    RFM = RandomForestRegressor(n_estimators=100, random_state=1)
    RFM.fit(X_train, y_train)

    # 保存模型和编码器
    dump(RFM, 'salary_prediction_model.joblib')
    dump(job_type_encoder, 'job_type_encoder.joblib')
    dump(school_encoder, 'school_encoder.joblib')
    dump(vectorizer, 'vectorizer.joblib')

    # 保存最大经验值
    np.save('max_experience.npy', max_experience)

    test_data = pd.DataFrame({
        '学历要求': ['本科', '硕士', '本科', '硕士', '大专'],
        '经验要求': [5, 3, 2, 4, 2],
        '职位名称': ['前端开发', '数据分析师', '软件工程师', 'python开发', 'java开发工程师'],
        '标签': ['html, css, 用户界面设计, js', 'python, Excel, pandas, 审计',
                 '编程, 软件开发, 数据结构, 算法', '数据挖掘, 统计分析, 机器学习, 数据可视化',
                 'java, sql, springboot, redis', ]
    })

    # 加载模型和编码器
    loaded_model = load('salary_prediction_model.joblib')
    loaded_job_type_encoder = load('job_type_encoder.joblib')
    loaded_school_encoder = load('school_encoder.joblib')
    loaded_vectorizer = load('vectorizer.joblib')
    loaded_max_experience = np.load('max_experience.npy')

    X_new = preprocess_data(test_data, loaded_job_type_encoder, loaded_school_encoder, loaded_vectorizer,
                            loaded_max_experience)
    predictions = predict_salary(X_new, loaded_model)
    print("预测薪资:", predictions)
>>>>>>> ba8f7ed2d439d0aeac02645bc4ff4958a15ae411
