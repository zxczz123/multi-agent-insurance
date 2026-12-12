from typing import Annotated

from fastapi import APIRouter, Request, Depends, Header
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette import EventSourceResponse, ServerSentEvent

from app.infra.database import get_session
from app.modules.chat.schema import ChatRequest
from app.modules.chat.service import ChatService

router = APIRouter(prefix="/api/v1/chat",tags=["保险顾问agent接口"])
def get_service(request:Request,session:AsyncSession = Depends(get_session)):
    return ChatService(session,request.app.state.agent)
@router.post("",response_class=EventSourceResponse)
async def chat(request:ChatRequest,service=Depends(get_service),user_id: int = Header(alias="x-user-id"),)->EventSourceResponse:
    async for sse in  service.chat_agent(request,user_id):
        yield sse
