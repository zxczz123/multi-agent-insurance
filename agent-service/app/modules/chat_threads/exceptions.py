from app.core.exceptions import ApplicationError


class ChatThreadNotFind(ApplicationError):
    status_code: int = 400,
    code: str = "ParamNotFount",
    message: str = "参数错误或会话不属于当前用户"