import os
from typing import NotRequired

from langchain.chat_models import init_chat_model
from langchain_core.messages import AIMessage, SystemMessage
from langgraph.graph import StateGraph

from app.agents.schemas import InsuranceAgentState
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

SYSTEM_MESSAGE = """
你是保险智能客服，负责处理与保险业务无关的普通聊天。

要求：
1. 回复友好、自然，最多两句话。
2. 不假装有个人经历、情感、实时信息或外部能力。
3. 不回答医疗、法律、投资等高风险专业建议。
4. 每次回复都自然引导用户回到保险产品、投保或理赔业务。
5. 超出能力范围时，如实说明无法提供。
""".strip()

MAX_CHITCHAT_COUNT = 3


class ChitchatState(InsuranceAgentState):
    """闲聊子Agent状态"""

    chitchat_count: NotRequired[int]
class ChitChatAgent:
    def __init__(self):
        self.model = init_chat_model(
            model="deepseek-flash",
            api_key=os.getenv("DEEPSEEK_API_KEY"),
            base_url=os.getenv("DEEPSEEK_BASE_URL"),
            extra_body={"thinking": {"type": "disabled"}},
        )
    async def chitchat(self,state:ChitchatState):
        if state["previous_workflow"] !="chitchat":
            state["chitchat_count"] = 0
        if state.get("chitchat_count",0)>=2:
            return {
                "messages":AIMessage("不能闲聊")
            }
        count = state.get("chitchat_count",0)
        response = await self.model.ainvoke([SystemMessage(SYSTEM_MESSAGE),*state["messages"]])
        return {
            "messages":response,
            "chitchat_count":count+1
        }
    async def build(self):
        builder = StateGraph(ChitchatState)
        builder.add_node("chitchat",self.chitchat)
        builder.set_entry_point("chitchat")
        builder.set_finish_point("chitchat")
        return builder.compile(checkpointer=True)
async def init_chitchat_agent():
    c = ChitChatAgent()
    agent = await c.build()
    return agent