"""
Pytest Tool — 让 LLM 生成 pytest 测试代码，然后在子进程中自动执行。
"""

import subprocess
import tempfile
import os

from langchain_core.messages import SystemMessage, HumanMessage
from utils.llm_client import get_llm


# ────────────────────── 生成 pytest 代码 ────────────────────── #

GENERATE_PROMPT = """\
你是一名测试工程师。请根据下面的 Python 源码，编写 pytest 单元测试。

要求：
1. 只输出纯 Python 代码，不要 Markdown 代码块标记
2. import 被测模块时使用 `from user_code import *`
3. 尽量覆盖正常路径、边界条件和异常
4. 不要使用任何外部依赖，只用 pytest 和 Python 标准库
5. 确保测试函数以 test_ 开头

源码：
```python
{code}
```
"""


def generate_pytest(code: str, llm_config: dict) -> str:
    """
    调用 LLM 为用户代码生成 pytest 测试代码。
    返回纯 Python 测试代码字符串。
    """
    llm = get_llm(llm_config)

    messages = [
        SystemMessage(content="你是一名专业的 Python 测试工程师。"),
        HumanMessage(content=GENERATE_PROMPT.format(code=code)),
    ]

    # 非流式调用，一次性拿到完整测试代码
    response = llm.invoke(messages)
    test_code = response.content.strip()

    # 去掉可能存在的 markdown 代码块标记
    if test_code.startswith("```"):
        lines = test_code.split("\n")
        # 去掉首行 ```python 和末行 ```
        lines = [l for l in lines if not l.strip().startswith("```")]
        test_code = "\n".join(lines)

    return test_code


# ────────────────────── 执行 pytest ────────────────────── #

def run_pytest(code: str, test_code: str, timeout: int = 15) -> dict:
    """
    将用户代码和测试代码写入临时目录，执行 pytest，返回结果。

    Returns:
        {
            "stdout":    str,
            "stderr":    str,
            "exit_code": int,
            "timed_out": bool,
            "test_code": str,   # 方便后续展示
        }
    """
    tmp_dir = tempfile.mkdtemp(prefix="pytest_")
    code_path = os.path.join(tmp_dir, "user_code.py")
    test_path = os.path.join(tmp_dir, "test_user_code.py")

    try:
        with open(code_path, "w", encoding="utf-8") as f:
            f.write(code)

        with open(test_path, "w", encoding="utf-8") as f:
            f.write(test_code)

        result = subprocess.run(
            ["python", "-m", "pytest", test_path, "-v", "--tb=short"],
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=tmp_dir,
        )

        return {
            "stdout": result.stdout,
            "stderr": result.stderr,
            "exit_code": result.returncode,
            "timed_out": False,
            "test_code": test_code,
        }

    except subprocess.TimeoutExpired:
        return {
            "stdout": "",
            "stderr": f"Pytest timed out after {timeout}s",
            "exit_code": -1,
            "timed_out": True,
            "test_code": test_code,
        }
    except Exception as e:
        return {
            "stdout": "",
            "stderr": str(e),
            "exit_code": -1,
            "timed_out": False,
            "test_code": test_code,
        }
    finally:
        # 清理临时文件
        try:
            os.remove(code_path)
            os.remove(test_path)
            os.rmdir(tmp_dir)
        except OSError:
            pass
