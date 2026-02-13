import asyncio
import sys

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from configs import SQLALCHEMY_DATABASE_URI
from server.db.base import Base

# 配置异步引擎
async_engine = create_async_engine(
    SQLALCHEMY_DATABASE_URI,
    echo=True,
    future=True
)

# 创建异步会话工厂
AsyncSessionLocal = sessionmaker(
    async_engine,
    class_=AsyncSession,
    expire_on_commit=False
)


async def create_tables(engine):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("数据库表结构创建完成！")


async def main():
    try:
        await create_tables(async_engine)
    finally:
        await async_engine.dispose()
        print("异步引擎已正确关闭！")


if __name__ == "__main__":
    # Windows平台特殊处理
    if sys.platform == 'win32':
        # 设置ProactorEventLoop以避免兼容性问题
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

    # 运行主函数
    asyncio.run(main())
