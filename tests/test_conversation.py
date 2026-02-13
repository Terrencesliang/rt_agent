# test_relation.py
import asyncio
import uuid
from server.db.session import AsyncSessionLocal  # 你的数据库会话
from server.db.models.user_model import UserModel
from server.db.models.conversation_model import ConversationModel

async def test_relation():
    # 1. 创建测试用户
    user_id = str(uuid.uuid4())
    new_user = UserModel(
        id=user_id,
        username="test_user",
        password_hash="test_hash"
    )

    # 2. 创建测试会话
    conv_id = str(uuid.uuid4())
    new_conv = ConversationModel(
        id=conv_id,
        user_id=user_id,
        name="测试会话",
        chat_type="private"
    )

    # 3. 写入数据库
    async with AsyncSessionLocal() as session:
        session.add(new_user)
        session.add(new_conv)
        await session.commit()

        # 4. 查询验证关联
        conv = await session.get(ConversationModel, conv_id)
        assert conv.user.id == user_id  # 验证关联正常
        assert conv.user.username == "test_user"
        print("关联关系验证成功！")

if __name__ == "__main__":
    asyncio.run(test_relation())