from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.ext.declarative import declarative_base, DeclarativeMeta
from sqlalchemy.orm import sessionmaker

# 所有模型继承这个 Base（只定义一次）
Base = declarative_base()

from configs import SQLALCHEMY_DATABASE_URI
import json


async_engine = create_async_engine(
    SQLALCHEMY_DATABASE_URI,
    echo=True,
)


AsyncSessionLocal = sessionmaker(bind=async_engine, class_=AsyncSession, expire_on_commit=False)





