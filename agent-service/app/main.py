import logging


import uvicorn
from fastapi import FastAPI,Request
from starlette.responses import JSONResponse

from app.agents.insurance_advisor import init_insurance_advisor
from app.agents.orchestrator import state_graph
from app.core.config import settings
from app.core.exceptions import ApplicationError
from app.core.logging import configure_logging,get_logger
from app.modules.chat_threads.exceptions import ChatThreadNotFind

configure_logging(settings.logging.level)
logger = get_logger(__name__)
from contextlib import asynccontextmanager
import sys
from app.infra.checkpointer import (
    close_checkpointer,
    init_checkpointer,
)
# 生命周期管理（预留）
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"【{settings.app.name}】应用启动中...")
    from app.infra.database import check_database, close_database
    from app.rag import close_rag # 导入模块就会初始化
    try:
        # 1.检查业务数据库连接
        await check_database()
        # 2.初始化Checkpointer
        checkpointer = await init_checkpointer()
        app.state.agent = await state_graph(checkpointer)
        yield
    finally:
        logger.info("应用关闭中... ")
        # 3.关闭Checkpointer连接池
        # 4.关闭RAG资源
        close_rag()
        await close_checkpointer()

        # 4.关闭SQLAlchemy连接池
        await close_database()

app = FastAPI(
    title=settings.app.name,
    debug=settings.app.debug,
    lifespan=lifespan,
)
from app.core.middleware import RateLimitMiddleware, RequestContextMiddleware
# 请求上下文（链路 ID + 耗时日志）放在最外层；限流只拦截对话接口
app.add_middleware(
    RateLimitMiddleware,
    max_requests=settings.app.chat_rate_limit_per_minute,
    window_seconds=60.0,
)
app.add_middleware(RequestContextMiddleware)
from app.modules.product.router import router as product_router
from app.modules.chat_threads.router import router as chat_router
from app.modules.chat.router import router as chat_router1
app.include_router(product_router)
app.include_router(chat_router)
app.include_router(chat_router1)
@app.exception_handler(ApplicationError)
def handle_exception(request:Request,appli:ApplicationError):
    logging.error(f"找不到会话,url:{request.url}")
    return JSONResponse(status_code=appli.status_code,content={"code":appli.code,"message":appli.message})
@app.get("/healthy")
async def healthy()->dict[str,str]:
    logger.info("健康检测接口正常")
    return {"status":"ok"}

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=settings.app.host,
        port=settings.app.port,
        reload=False,
        loop= "asyncio:SelectorEventLoop" if sys.platform == "win32" else "auto",
    )