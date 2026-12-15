from app.core.exceptions import ApplicationError


class ChatThreadNotFind(ApplicationError):
    status_code: int = 404
    code: str = "CHAT_THREAD_NOT_FOUND"
    message: str = "会话不存在或不属于当前用户"
