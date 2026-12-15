"""Agent 通用中间件集合。

把生产中常用的 Agent 治理能力集中在 ``build_agent_middleware`` 中，供各子 Agent 复用：

1. ``PIIMiddleware``：手机号 / 身份证号在进入模型与流式输出前做掩码脱敏。
2. ``SummarizationMiddleware``：会话消息数超过阈值时自动摘要历史，控制上下文长度。
3. ``ModelCallLimitMiddleware``：限制单轮 Agent 的模型调用次数，防止循环调用。
4. ``ToolRetryMiddleware``：工具瞬时异常自动重试。
5. ``ToolErrorMiddleware``：工具最终失败时转成 ``ToolMessage`` 返回给模型，
   避免出现“有 tool_calls 却没有对应 ToolMessage”的悬空历史（会导致后续请求 400）。
"""

from langchain.agents.middleware import (
    ModelCallLimitMiddleware,
    PIIMiddleware,
    SummarizationMiddleware,
    ToolErrorMiddleware,
    ToolRetryMiddleware,
)
from langchain.chat_models import init_chat_model

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

PHONE_PATTERN = r"(?<!\d)1[3-9]\d{9}(?!\d)"
ID_CARD_PATTERN = r"(?<!\d)\d{17}[\dXx](?!\d)"

# 会话消息超过该数量时触发摘要压缩
SUMMARY_TRIGGER_MESSAGES = 40
# 压缩后保留的最近消息数量
SUMMARY_KEEP_MESSAGES = 12
# 单轮 Agent 最多允许的模型调用次数
MAX_MODEL_CALLS_PER_RUN = 8


def _on_tool_error(exc: Exception, request) -> str:
    """工具执行异常时返回友好文本，交给模型继续处理。"""

    tool_call = getattr(request, "tool_call", None) or {}
    tool_name = tool_call.get("name", "unknown") if isinstance(tool_call, dict) else "unknown"
    logger.warning(
        "工具执行失败",
        tool=tool_name,
        error_type=type(exc).__name__,
        error=str(exc),
    )
    return (
        f"工具 {tool_name} 执行失败（{type(exc).__name__}），"
        "暂时无法获取所需数据，请稍后重试或换一种问法。"
    )


def build_agent_middleware() -> list:
    """构造各子 Agent 共用的中间件列表。"""

    summary_model = init_chat_model(
        model=settings.llm.chat_model,
        api_key=settings.llm.api_key,
        extra_body={"thinking": {"type": "disabled"}},
    )
    return [
        # 敏感信息脱敏：输入与流式输出都做掩码
        PIIMiddleware(
            "phone",
            detector=PHONE_PATTERN,
            strategy="mask",
            apply_to_input=True,
            apply_to_output=True,
        ),
        PIIMiddleware(
            "id_card",
            detector=ID_CARD_PATTERN,
            strategy="mask",
            apply_to_input=True,
            apply_to_output=True,
        ),
        # 历史消息过多时自动摘要，保留最近若干条
        SummarizationMiddleware(
            model=summary_model,
            trigger=("messages", SUMMARY_TRIGGER_MESSAGES),
            keep=("messages", SUMMARY_KEEP_MESSAGES),
        ),
        # 限制单轮模型调用次数，防止工具循环
        ModelCallLimitMiddleware(
            run_limit=MAX_MODEL_CALLS_PER_RUN,
            exit_behavior="end",
        ),
        # 工具瞬时失败自动重试
        ToolRetryMiddleware(
            max_retries=2,
            initial_delay=0.5,
            max_delay=4.0,
        ),
        # 工具最终失败转换为 ToolMessage，保证 tool_calls 与 ToolMessage 成对
        ToolErrorMiddleware(on_error=_on_tool_error),
    ]
