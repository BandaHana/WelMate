"""
WelMate 财伴 - 一键启动入口
同时启动 FastAPI (后端) + Streamlit (前端)
"""

import subprocess
import sys
import os
import signal
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent


def _resolve_python() -> str:
    """优先使用项目内 .venv 的解释器（已装齐 fastapi/uvicorn/streamlit 等）。

    避免：系统 python 只装了部分依赖，导致 uvicorn 或 streamlit 子进程起来即崩。
    """
    venv_python = BASE_DIR / ".venv" / "bin" / "python"
    if venv_python.exists():
        return str(venv_python)
    return sys.executable


def main():
    # Windows 控制台默认 GBK，无法输出中文，强制 UTF-8
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")  # 传递给子进程
    for stream in (sys.stdout, sys.stderr):
        if stream and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    # 加载 .env
    from dotenv import load_dotenv
    load_dotenv()

    api_port = os.getenv("API_PORT", "8000")
    streamlit_port = os.getenv("STREAMLIT_PORT", "8501")

    print(f"启动 WelMate 财伴")
    print(f"  后端 API:  http://localhost:{api_port}")
    print(f"  前端页面:  http://localhost:{streamlit_port}")
    print("=" * 40)

    python_cmd = _resolve_python()

    # 启动 FastAPI
    fastapi_proc = subprocess.Popen(
        [python_cmd, "-m", "uvicorn", "backend.app:app",
         "--host", "0.0.0.0", "--port", api_port, "--reload"],
        # 继承 stdio：main.py 不读取子进程输出，PIPE 会导致后台长跑时管道阻塞/挂起
    )

    # 启动 Streamlit
    streamlit_proc = subprocess.Popen(
        [python_cmd, "-m", "streamlit", "run", "frontend/app.py",
         "--server.port", streamlit_port, "--server.headless", "true"],
        # 同上，继承 stdio
    )

    def cleanup(*_):
        for proc in (fastapi_proc, streamlit_proc):
            if proc.poll() is None:
                proc.terminate()
        sys.exit(0)

    signal.signal(signal.SIGINT, cleanup)
    signal.signal(signal.SIGTERM, cleanup)

    try:
        fastapi_proc.wait()
    except KeyboardInterrupt:
        cleanup()
    finally:
        # 如果后端先退出，前端也不要继续孤跑
        if streamlit_proc.poll() is None:
            streamlit_proc.terminate()


if __name__ == "__main__":
    main()
