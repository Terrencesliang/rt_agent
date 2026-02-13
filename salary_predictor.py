<<<<<<< HEAD
import numpy as np
import pandas as pd
import os
# 修改为绝对导入
from train_model.salary_prediction import preprocess_data, predict_salary, load, format_predictions


def predict_salary2(test_data):
    # 获取当前脚本所在目录
    current_dir = os.path.dirname(os.path.abspath(__file__))
    # 修正模型文件所在目录
    model_dir = os.path.join(current_dir, 'train_model')

    # 加载模型和编码器
    model_path = os.path.join(model_dir, 'salary_prediction_model.joblib')
    loaded_model = load(model_path)

    job_type_encoder_path = os.path.join(model_dir, 'job_type_encoder.joblib')
    loaded_job_type_encoder = load(job_type_encoder_path)

    school_encoder_path = os.path.join(model_dir, 'school_encoder.joblib')
    loaded_school_encoder = load(school_encoder_path)

    vectorizer_path = os.path.join(model_dir, 'vectorizer.joblib')
    loaded_vectorizer = load(vectorizer_path)

    max_experience_path = os.path.join(model_dir, 'max_experience.npy')
    loaded_max_experience = np.load(max_experience_path)

    X_new = preprocess_data(test_data, loaded_job_type_encoder, loaded_school_encoder, loaded_vectorizer,
                            loaded_max_experience)
    predictions = predict_salary(X_new, loaded_model)
    formatted = format_predictions(predictions)
    formatted = formatted[0].split('-')[0]
    print("预测薪资:", formatted)
=======
import numpy as np
import pandas as pd
import os
# 修改为绝对导入
from train_model.salary_prediction import preprocess_data, predict_salary, load, format_predictions


def predict_salary2(test_data):
    # 获取当前脚本所在目录
    current_dir = os.path.dirname(os.path.abspath(__file__))
    # 修正模型文件所在目录
    model_dir = os.path.join(current_dir, 'train_model')

    # 加载模型和编码器
    model_path = os.path.join(model_dir, 'salary_prediction_model.joblib')
    loaded_model = load(model_path)

    job_type_encoder_path = os.path.join(model_dir, 'job_type_encoder.joblib')
    loaded_job_type_encoder = load(job_type_encoder_path)

    school_encoder_path = os.path.join(model_dir, 'school_encoder.joblib')
    loaded_school_encoder = load(school_encoder_path)

    vectorizer_path = os.path.join(model_dir, 'vectorizer.joblib')
    loaded_vectorizer = load(vectorizer_path)

    max_experience_path = os.path.join(model_dir, 'max_experience.npy')
    loaded_max_experience = np.load(max_experience_path)

    X_new = preprocess_data(test_data, loaded_job_type_encoder, loaded_school_encoder, loaded_vectorizer,
                            loaded_max_experience)
    predictions = predict_salary(X_new, loaded_model)
    formatted = format_predictions(predictions)
    formatted = formatted[0].split('-')[0]
    print("预测薪资:", formatted)
>>>>>>> ba8f7ed2d439d0aeac02645bc4ff4958a15ae411
    return formatted