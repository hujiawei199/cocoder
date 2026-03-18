from typing import Any, Dict, List, Optional, TypedDict
from langchain_core.messages import BaseMessage


class AgentState(TypedDict, total=False):
    messages: List[BaseMessage]
    config: Dict[str, Any]
    round: int
    # ── 新增：工具结果 ──
    user_code: str              # 从用户输入中提取的原始代码
    sandbox_result: Dict[str, Any]   # sandbox 执行结果
    pytest_code: str            # LLM 生成的测试代码
    pytest_result: Dict[str, Any]    # pytest 执行结果