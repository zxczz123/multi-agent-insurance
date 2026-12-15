from langchain_core.messages import AIMessage, BaseMessage
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.constants import START, END
from langgraph.graph import StateGraph
from langgraph.types import Command

from app.agents.chitchat import init_chitchat_agent
from app.agents.insurance_advisor import init_insurance_advisor
from app.agents.schemas import InsuranceAgentState, RouteResult
from app.agents.intent_router import routerr

async def router(state:InsuranceAgentState):
    previous_workflow = state.get("active_workflow", "")
    context = f"上一个工作流的意图：{previous_workflow}\n上一个工作流的最后答复：{find_previous_ai_message(state['messages'])}"
    result =await routerr.route(state["messages"][-1].text,context)
    if isinstance(result, str):
        return Command(
            update={
                "messages": [AIMessage(content=result)],
                "previous_workflow": previous_workflow,
                "active_workflow": "chitchat",
            },
            goto=END,
        )

    # 4.2.返回RouteResult，记录上轮工作流、本轮工作流
    return Command(
        update={
            "previous_workflow": previous_workflow,
            "active_workflow": result.intent
        },
        goto=result.intent,
    )

def find_previous_ai_message(messages: list[BaseMessage]) -> str:
    """查找本轮用户消息之前最近一条可展示的AI回复"""

    for message in reversed(messages[:-1]):
        # 跳过非AIMessage
        if not isinstance(message, AIMessage):
            continue
        # 跳过工具消息
        if message.tool_calls:
            continue
        # 如果是正常AIMessage，直接返回
        if message.text:
            return message.text
    # 如果是空消息
    return ""

def claim(state: InsuranceAgentState):
    return {"messages":AIMessage("理赔功能未完善")}
def human_off(state: InsuranceAgentState):
    return {"messages":AIMessage("转人工功能未完善")}
def fallback(state: InsuranceAgentState):
    return {"messages":AIMessage("未识别功能")}
async def state_graph(checkpointer:AsyncPostgresSaver):
    builder = StateGraph(InsuranceAgentState)
    builder.add_node("router",router)
    builder.add_node("recommendation_plan",await init_insurance_advisor())
    builder.add_node("chitchat", await init_chitchat_agent())
    builder.add_node("claim", claim)
    builder.add_node("human_handoff", human_off)
    builder.add_node("fallback", fallback)
    builder.add_edge(START,"router")
    builder.add_edge("recommendation_plan",END)
    builder.add_edge("chitchat", END)
    builder.add_edge("claim", END)
    builder.add_edge("human_handoff", END)
    builder.add_edge("fallback", END)

    return builder.compile(checkpointer=checkpointer)
