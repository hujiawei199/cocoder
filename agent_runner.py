from dotenv import load_dotenv
from agent_state import AgentState
from nodes.review_node import stream_review_node

load_dotenv()


def build_state(
    user_input: str,
    language="Python",
    focus_areas=None,
    detail_level=2,
    model="Doubao-Seed-2.0-Code",
    history=None,
):
    if focus_areas is None:
        focus_areas = ["逻辑错误", "性能", "安全"]

    if history is None:
        history = []

    return {
        "messages": history + [
            {"role": "user", "content": user_input}
        ],
        "config": {
            "language": language,
            "focus_areas": focus_areas,
            "detail_level": detail_level,
            "model": model
        },
        # 工具结果初始为空
        "user_code": "",
        "sandbox_result": {},
        "pytest_code": "",
        "pytest_result": {},
    }


def stream_agent(
    user_input: str,
    language="Python",
    focus_areas=None,
    detail_level=2,
    model="Doubao-Seed-2.0-Code",
    history=None,
):
    """
    yield 结构化消息:
      {"type": "status", "text": "..."}  — 工具进度
      {"type": "token",  "text": "..."}  — LLM token
    """
    state = build_state(
        user_input,
        language,
        focus_areas,
        detail_level,
        model,
        history,
    )

    for chunk in stream_review_node(state):
        yield chunk