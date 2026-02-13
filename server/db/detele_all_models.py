import asyncio
import sys
from sqlalchemy.ext.asyncio import create_async_engine
from configs import SQLALCHEMY_DATABASE_URI
from server.db.base import Base

# 配置异步引擎
async_engine = create_async_engine(
    SQLALCHEMY_DATABASE_URI,
    echo=True,  # 调试模式，生产环境可设为False
    future=True
)


async def drop_tables(engine):
    """删除数据库表结构"""
    async with engine.begin() as conn:
        # 同步执行DDL操作删除所有表
        await conn.run_sync(Base.metadata.drop_all)
    print("数据库表结构已删除")


async def main():
    """主异步函数，确保正确管理引擎生命周期"""
    try:
        # 执行表删除操作
        await drop_tables(async_engine)
    finally:
        # 重要：关闭异步引擎并等待所有连接释放
        await async_engine.dispose()
        print("异步引擎已正确关闭")


if __name__ == "__main__":
    # Windows平台特殊处理
    if sys.platform == 'win32':
        # 设置ProactorEventLoop以避免兼容性问题
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

    # 运行主函数
    asyncio.run(main())