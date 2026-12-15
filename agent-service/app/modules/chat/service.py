
from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage, ToolMessage
from langgraph.graph.message import RemoveMessage
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette import ServerSentEvent

from app.modules.chat.schema import ChatRequest
from app.modules.chat_threads.exceptions import ChatThreadNotFind
from app.modules.chat_threads.repository import ChatThreadRepository


class ChatService:
    def __init__(self,session:AsyncSession,agent):
        self.agent = agent
        self.repository= ChatThreadRepository(session)

    async def _repair_dangling_tool_calls(self,config:dict)->None:
        """修复历史中“只有 tool_calls、没有对应 ToolMessage”的 AI 消息。

        这类脏数据通常来自上一次运行被中断（进程退出/请求取消），会让模型
        在后续请求里直接返回 400（insufficient tool messages following
        tool_calls message）。修复方式：丢弃悬空 AI 消息之后的普通消息，
        再为每个悬空的 tool_call_id 补一条占位的 ToolMessage。
        """
        snapshot = await self.agent.aget_state(config)
        messages = list((snapshot.values or {}).get("messages",[]))
        pending:dict[str,str] = {}
        owner_index:int | None = None
        for index,message in enumerate(messages):
            if isinstance(message,AIMessage) and message.tool_calls:
                pending = {tc["id"]:tc.get("name","") for tc in message.tool_calls}
                owner_index = index
            elif isinstance(message,ToolMessage):
                pending.pop(message.tool_call_id,None)
            elif pending:
                # 悬空 tool_call 后面出现了普通消息，说明这一轮被中断了
                break
        if not pending or owner_index is None:
            return
        updates:list = []
        for message in messages[owner_index + 1:]:
            if message.id is not None:
                updates.append(RemoveMessage(id=message.id))
        for tool_call_id,name in pending.items():
            updates.append(ToolMessage(
                content="工具调用未正常完成，未获取到结果。",
                tool_call_id=tool_call_id,
                name=name or None,
            ))
        await self.agent.aupdate_state(config,{"messages":updates})

    async def chat_agent(self, request:ChatRequest, user_id:int):
        chat_thread = await self.repository.rename(user_id,str(request.thread_id))
        if not chat_thread:
            raise ChatThreadNotFind()
        config = {"configurable":{"thread_id":request.thread_id}}
        await self._repair_dangling_tool_calls(config)
        _pro = {"messages":[HumanMessage(request.message)]}
        async for chunk, metadata in self.agent.astream(
                _pro,
                config,
                stream_mode="messages",
        ):
            # 只向前端推送模型输出；工具节点产生的 ToolMessage/ToolMessageChunk 不直接透传，
            # 否则原始 JSON 会混进回复文本里。普通节点返回的是完整 AIMessage，而非流式 AIMessageChunk，
            # 两者都要处理，否则像 chitchat/fallback 这类固定回复会被丢掉。
            if not isinstance(chunk, (AIMessage, AIMessageChunk)):
                continue
            # chunk 是 AIMessage/AIMessageChunk，直接取文本内容
            text = chunk.content if isinstance(chunk.content, str) else ""
            if text:
                yield ServerSentEvent(data=text, event="message")

        yield ServerSentEvent(data="done", event="END")
