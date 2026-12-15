from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.graph import StateGraph

from app.agents.middleware import build_agent_middleware
from app.agents.schemas import InsuranceAgentState
from app.agents.tools import query_candidates, retrieve_insurance_clause
from app.core.config import settings

from app.core.logging import get_logger
logger = get_logger(__name__)


SYSTEM_PROMPT = """
你是“安心保”的智能保险顾问。
你需要使用专业、准确、容易理解的语言回答用户的保险问题。
当信息不足时，应先向用户追问，不要编造保险产品或保障内容。
"""
async def init_insurance_advisor():
    model = init_chat_model(
        model = settings.llm.chat_model,
        api_key = settings.llm.api_key
    )
    agent = create_agent(
        model = model,
        tools=[query_candidates,retrieve_insurance_clause],
        middleware=build_agent_middleware(),
        checkpointer=True,
        system_prompt=SYSTEM_PROMPT
    )
    logger.info("保险顾问初始化成功~✅️")
    return agent
