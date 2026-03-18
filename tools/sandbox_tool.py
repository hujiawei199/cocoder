"""
Sandbox Tool — 在隔离的子进程中执行用户代码，捕获 stdout / stderr / exit_code。
"""

import subprocess
import tempfile
import os


def run_code_in_sandbox(code: str, timeout: int = 10) -> dict:
    """
    将 code 写入临时 .py 文件，用 subprocess 执行，返回运行结果。

    Returns:
        {
            "stdout":    str,
            "stderr":    str,
            "exit_code": int,
            "timed_out": bool,
        }
    """
    tmp_dir = tempfile.mkdtemp(prefix="sandbox_")
    code_path = os.path.join(tmp_dir, "user_code.py")

    try:
        with open(code_path, "w", encoding="utf-8") as f:
            f.write(code)

        result = subprocess.run(
            ["python", code_path],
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
        }

    except subprocess.TimeoutExpired:
        return {
            "stdout": "",
            "stderr": f"Execution timed out after {timeout}s",
            "exit_code": -1,
            "timed_out": True,
        }
    except Exception as e:
        return {
            "stdout": "",
            "stderr": str(e),
            "exit_code": -1,
            "timed_out": False,
        }
    finally:
        # 清理临时文件
        try:
            os.remove(code_path)
            os.rmdir(tmp_dir)
        except OSError:
            pass
