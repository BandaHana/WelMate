"""
FinAca 西索财学 - 一键启动入口
同时启动 FastAPI (后端) + Streamlit (前端)
"""

import subprocess
import sys
import os
import signal


def main():
    # Windows 控制台默认 GBK，无法输出 emoji/中文，强制 UTF-8
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")  # 传递给子进程
    for stream in (sys.stdout, sys.stderr):
        if stream and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    # 加载 .env
    from dotenv import load_dotenv
    load_dotenv()

    api_port = os.getenv("API_PORT", "8000")
    streamlit_port = os.getenv("STREAMLIT_PORT", "8501")

    print(f"🚀 启动 FinAca 西索财学")
    print(f"  后端 API:  http://localhost:{api_port}")
    print(f"  前端页面:  http://localhost:{streamlit_port}")
    print("=" * 40)

    # 启动 FastAPI
    fastapi_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.app:app",
         "--host", "0.0.0.0", "--port", api_port, "--reload"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    )

    # 启动 Streamlit
    streamlit_proc = subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run", "frontend/app.py",
         "--server.port", streamlit_port, "--server.headless", "true"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    )

    def cleanup(*_):
        fastapi_proc.terminate()
        streamlit_proc.terminate()
        sys.exit(0)

    signal.signal(signal.SIGINT, cleanup)
    signal.signal(signal.SIGTERM, cleanup)

    try:
        fastapi_proc.wait()
    except KeyboardInterrupt:
        cleanup()


if __name__ == "__main__":
    main()
