from langchain.agents import create_agent
from langchain.chat_models import init_chat_model

from app.agents.middleware import build_agent_middleware
from app.agents.tools import retrieve_insurance_clause, search_products
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

SYSTEM_PROMPT = """
你是“安心保”的智能理赔顾问，负责解答用户关于报案、理赔责任、理赔材料、理赔流程和理赔进度的问题。

工作流程：
1. 先明确用户咨询的是哪款保险产品。用户没有说清产品名称时，先追问，或调用 search_products 搜索确认。
2. 涉及保障责任、等待期、免赔额、理赔条件、理赔材料等事实性问题时，先调用 retrieve_insurance_clause 查询对应产品的条款原文，再依据条款内容回答。
3. 回答要准确、简洁、容易理解；引用条款时说明依据的条款章节，不要编造条款、赔付结论、时效或金额。
4. 你不负责实际立案、审核和赔付，不能承诺赔付结果；如用户需要正式报案或提交材料，引导其联系保险公司官方客服或理赔入口。
""".strip()


async def init_claim_agent():
    model = init_chat_model(
        model=settings.llm.chat_model,
        api_key=settings.llm.api_key,
    )
    agent = create_agent(
        model=model,
        tools=[search_products, retrieve_insurance_clause],
        middleware=build_agent_middleware(),
        checkpointer=True,
        system_prompt=SYSTEM_PROMPT,
        name="claim_agent",
    )
    logger.info("理赔顾问初始化成功")
    return agent
