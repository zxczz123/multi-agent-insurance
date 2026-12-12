
from langchain_core.messages import HumanMessage
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette import ServerSentEvent

from app.modules.chat.schema import ChatRequest
from app.modules.chat_threads.exceptions import ChatThreadNotFind
from app.modules.chat_threads.repository import ChatThreadRepository


class ChatService:
    def __init__(self,session:AsyncSession,agent):
        self.agent = agent
        self.repository= ChatThreadRepository(session)
    async def chat_agent(self, request:ChatRequest, user_id:int):
        chat_thread = await self.repository.rename(user_id,str(request.thread_id))
        if not chat_thread:
            raise ChatThreadNotFind()
        _pro = {"messages":[HumanMessage(request.message)]}
        config = {"configurable":{"thread_id":request.thread_id}}
        async for chunk, metadata in self.agent.astream(
                _pro,
                config,
                stream_mode="messages",
        ):
            # chunk 是 AIMessageChunk，直接取文本内容
            text = chunk.content if isinstance(chunk.content, str) else ""
            if text:
                yield ServerSentEvent(data=text, event="message")

        yield ServerSentEvent(data="done", event="END")