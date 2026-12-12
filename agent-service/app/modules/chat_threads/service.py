from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.chat_threads.models import ChatThread
from app.modules.chat_threads.repository import ChatThreadRepository
from app.modules.chat_threads.schemas import ChatThreadCreate


class ChatThreadService:
    def __init__(self,session:AsyncSession):
        self.session = session
        self.repository = ChatThreadRepository(session)
    async def add(self,user_id:int,request:ChatThreadCreate)->ChatThread:
        async with self.session.begin():
            ct = ChatThread(user_id=user_id,title=request.title)
            await self.repository.add(ct)
        return ct
    async def find(self,user_id:int):
        return await self.repository.find(user_id)