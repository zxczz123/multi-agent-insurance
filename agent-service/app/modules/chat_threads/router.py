from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, Depends, Request, Response, status

from app.core.logging import get_logger
from app.infra.database import get_session
from app.modules.chat_threads.schemas import ChatThreadResponse, ChatThreadCreate, ChatHistoryResponse
from app.modules.chat_threads.service import ChatThreadService

logger = get_logger(__name__)

router = APIRouter(prefix="/api/v1/chat-threads",tags=["对话管理"])
def get_service(request:Request,session=Depends(get_session),)->ChatThreadService:
    agent = request.app.state.agent
    return ChatThreadService(session,agent)
@router.post("",response_model=ChatThreadResponse)
async def add(request:ChatThreadCreate,user_id:Annotated[int,Header(alias="x-user-id")],service=Depends(get_service))->ChatThreadResponse:
    return await service.add(user_id,request)
@router.get("",response_model=list[ChatThreadResponse])
async def find(user_id:Annotated[int,Header(alias="x-user-id")],service=Depends(get_service))->list[ChatThreadResponse]:
    return await service.find(user_id)
@router.patch("/{thread_id}",response_model=ChatThreadResponse)
async def rename(request:ChatThreadCreate,user_id:Annotated[int,Header(alias="x-user-id")],thread_id:str,service=Depends(get_service))->ChatThreadResponse:
    return await service.rename(user_id,thread_id,request.title)
@router.delete("/{thread_id}",status_code=status.HTTP_204_NO_CONTENT)
async def delete(thread_id:str,request:Request,user_id:Annotated[int,Header(alias="x-user-id")],service=Depends(get_service))->Response:
    # 1.删除业务库中的会话记录（不存在或不属于当前用户时抛 404）
    await service.delete(user_id,thread_id)
    # 2.清理 LangGraph 中该会话的检查点（历史消息、写入记录）
    checkpointer = getattr(getattr(request.app.state,"agent",None),"checkpointer",None)
    if checkpointer is not None:
        try:
            await checkpointer.adelete_thread(thread_id)
        except Exception:
            logger.exception("清理会话检查点失败",thread_id=thread_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
@router.get("/{thread_id}/messages",response_model=ChatHistoryResponse)
async def query(thread_id:UUID,user_id:Annotated[int,Header(alias="x-user-id")],service=Depends(get_service))->ChatHistoryResponse:
    return await service.query(user_id,thread_id)
