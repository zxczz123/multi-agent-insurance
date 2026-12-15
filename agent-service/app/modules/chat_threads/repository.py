from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.chat_threads.models import ChatThread
from app.modules.chat_threads.schemas import ChatThreadCreate


class ChatThreadRepository:
    def __init__(self,session:AsyncSession):
        self.session = session
    async def add(self,chat_thread:ChatThread):
         self.session.add(chat_thread)
    async def find(self,user_id:int):
        result = await self.session.scalars(
            select(ChatThread).where(ChatThread.user_id==user_id).order_by(ChatThread.updated_at.desc(),ChatThread.created_at.desc())
        )
        return result
    async def get(self,user_id:int,id:str)->ChatThread|None:
        return await self.session.scalar(
            select(ChatThread).where(ChatThread.user_id==user_id,ChatThread.id==id)
        )
    async def rename(self,user_id:int,id:str)->ChatThread:
        return await self.session.scalar(
            select(ChatThread).where(ChatThread.user_id==user_id,ChatThread.id==id)
        )
    async def delete(self,chat_thread:ChatThread)->None:
        await self.session.delete(chat_thread)
