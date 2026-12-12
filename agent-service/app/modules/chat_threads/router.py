from typing import Annotated

from fastapi import APIRouter, Header, Depends

from app.infra.database import get_session
from app.modules.chat_threads.schemas import ChatThreadResponse, ChatThreadCreate
from app.modules.chat_threads.service import ChatThreadService

router = APIRouter(prefix="/api/v1/chat-threads",tags=["对话管理"])
def get_service(session=Depends(get_session))->ChatThreadService:
    return ChatThreadService(session)
@router.post("",response_model=ChatThreadResponse)
async def add(request:ChatThreadCreate,user_id:Annotated[int,Header(alias="x-user-id")],service=Depends(get_service))->ChatThreadResponse:
    return await service.add(user_id,request)
@router.get("",response_model=list[ChatThreadResponse])
async def find(user_id:Annotated[int,Header(alias="x-user-id")],service=Depends(get_service))->list[ChatThreadResponse]:
    return await service.find(user_id)