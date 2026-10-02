"""Launch WelMate's API and UI, with readiness and child-process cleanup."""
import argparse
import importlib.util
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time
from urllib.request import urlopen
from urllib.error import URLError

BASE_DIR = Path(__file__).resolve().parent


def _resolve_python():
    candidate = BASE_DIR / '.venv' / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    return str(candidate) if candidate.exists() else sys.executable


def check_port(host, port):
    with socket.socket() as sock:
        try:
            sock.bind((host, port))
        except OSError as exc:
            raise RuntimeError(f'端口 {host}:{port} 不可用：{exc}') from exc


def main():
    from dotenv import load_dotenv
    load_dotenv(BASE_DIR / '.env')
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true', help='检查配置、依赖和端口后退出')
    args = parser.parse_args()
    python = _resolve_python()
    api_host = os.getenv('API_HOST', '127.0.0.1')
    api_port = int(os.getenv('API_PORT', '8000'))
    ui_port = int(os.getenv('STREAMLIT_PORT', '8501'))
    if not all(1 <= p <= 65535 for p in (api_port, ui_port)) or api_port == ui_port:
        raise RuntimeError('前后端端口必须不同，且位于 1–65535')
    subprocess.run([python, '-c', 'import fastapi, uvicorn, streamlit, sqlalchemy, openai, httpx, dotenv'], check=True)
    check_port(api_host, api_port)
    check_port('127.0.0.1', ui_port)
    if args.check:
        print('配置、依赖、端口检查通过')
        return
    env = {**os.environ, 'PYTHONIOENCODING': 'utf-8'}
    env.setdefault('API_BASE_URL', f'http://127.0.0.1:{api_port}')
    children = []

    def stop(*_):
        for proc in children:
            if proc.poll() is None:
                proc.terminate()
        for proc in children:
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill(); proc.wait()

    def handle_signal(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)
    try:
        command = [python, '-m', 'uvicorn', 'backend.app:app', '--host', api_host, '--port', str(api_port)]
        if os.getenv('DEV_RELOAD', '').lower() in ('1', 'true'):
            command.append('--reload')
        children.append(subprocess.Popen(command, cwd=BASE_DIR, env=env))
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if children[0].poll() is not None:
                raise RuntimeError('后端启动失败，请查看日志')
            try:
                with urlopen(f'http://127.0.0.1:{api_port}/health', timeout=1) as response:
                    if response.status == 200:
                        break
            except (URLError, TimeoutError):
                time.sleep(.2)
        else:
            raise RuntimeError('后端健康检查超时')
        children.append(subprocess.Popen([python, '-m', 'streamlit', 'run', 'frontend/app.py',
                        '--server.port', str(ui_port), '--server.address', '127.0.0.1',
                        '--server.headless', 'true'], cwd=BASE_DIR, env=env))
        print(f'WelMate：http://127.0.0.1:{ui_port}  API：http://127.0.0.1:{api_port}/docs', flush=True)
        while all(proc.poll() is None for proc in children):
            time.sleep(.3)
        raise RuntimeError('前端或后端退出，已停止所有子进程')
    except KeyboardInterrupt:
        pass
    finally:
        stop()


if __name__ == '__main__':
    main()
