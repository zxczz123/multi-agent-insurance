from uuid import UUID

from langchain_core.messages import HumanMessage, AIMessage
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.chat_threads.exceptions import ChatThreadNotFind
from app.modules.chat_threads.models import ChatThread
from app.modules.chat_threads.repository import ChatThreadRepository
from app.modules.chat_threads.schemas import ChatThreadCreate, ChatMessageResponse, ChatHistoryResponse


class ChatThreadService:
    def __init__(self,session:AsyncSession,agent):
        self.session = session
        self.agent = agent
        self.repository = ChatThreadRepository(session)
    async def add(self,user_id:int,request:ChatThreadCreate)->ChatThread:
        async with self.session.begin():
            ct = ChatThread(user_id=user_id,title=request.title)
            await self.repository.add(ct)
        return ct
    async def find(self,user_id:int):
        return await self.repository.find(user_id)
    async def rename(self,user_id:int,id:str,title:str)->ChatThread:
        async with self.session.begin():
            chat = await self.repository.get(user_id,id)
            if chat is None:
                raise ChatThreadNotFind()
            chat.title=title
            await self.session.flush()
            await self.session.refresh(chat)
            return chat
    async def delete(self,user_id:int,id:str)->None:
        async with self.session.begin():
            chat = await self.repository.get(user_id,id)
            if chat is None:
                raise ChatThreadNotFind()
            await self.agent.checkpointer.adelete_thread(id)
            await self.repository.delete(chat)
    async def query(self,user_id:int,thread_id:UUID)->ChatHistoryResponse:
        chat = await self.repository.get(user_id,str(thread_id))
        if not chat:
            raise ChatThreadNotFind()
        config = {"configurable":{"thread_id":thread_id}}
        snapshot = await self.agent.aget_state(config)
        messages: list[ChatMessageResponse] = []
        for message in (snapshot.values or {}).get("messages",[]):
            if isinstance(message,HumanMessage):
                role = "user"
            elif isinstance(message,AIMessage):
                role = "assistant"
            else:
                # 工具消息/系统消息不在历史接口里展示
                continue
            if message.text:
                messages.append(ChatMessageResponse(role=role,content=message.text))
        return ChatHistoryResponse(thread_id=thread_id,messages=messages)
