"""Launch WelMate's API and UI, with readiness and child-process cleanup."""
import argparse
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

BASE_DIR = Path(__file__).resolve().parent
LOCAL_HTTP = build_opener(ProxyHandler({}))


def _resolve_python():
    candidate = BASE_DIR / '.venv' / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    return str(candidate) if candidate.exists() else sys.executable


def check_port(host, port):
    with socket.socket() as sock:
        if os.name != 'nt':
            # Match the servers' Unix bind behavior after a recent shutdown.
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, port))
        except OSError as exc:
            raise RuntimeError(f'端口 {host}:{port} 不可用：{exc}') from exc


def wait_until_ready(proc, url, label, check_stop):
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        check_stop()
        if proc.poll() is not None:
            raise RuntimeError(f'{label}启动失败，请查看日志')
        try:
            with LOCAL_HTTP.open(url, timeout=1) as response:
                if response.status == 200:
                    return
        except (URLError, TimeoutError):
            time.sleep(.2)
    raise RuntimeError(f'{label}健康检查超时')


def run(check_only=False, *, stop_requested=None, on_ready=None, desktop=False):
    from dotenv import load_dotenv
    load_dotenv(BASE_DIR / '.env')
    python = _resolve_python()
    api_host = os.getenv('API_HOST', '127.0.0.1')
    api_port = int(os.getenv('API_PORT', '8000'))
    ui_port = int(os.getenv('STREAMLIT_PORT', '8501'))
    if not all(1 <= p <= 65535 for p in (api_port, ui_port)) or api_port == ui_port:
        raise RuntimeError('前后端端口必须不同，且位于 1–65535')
    child_options = {}
    if desktop:
        child_options['stdin'] = subprocess.DEVNULL
        child_options['stdout'] = sys.stderr
        if os.name == 'nt':
            child_options['creationflags'] = subprocess.CREATE_NO_WINDOW
    subprocess.run(
        [python, '-c', 'import fastapi, uvicorn, streamlit, sqlalchemy, openai, httpx, dotenv'],
        check=True, **child_options,
    )
    check_port(api_host, api_port)
    check_port('127.0.0.1', ui_port)
    if check_only:
        print('配置、依赖、端口检查通过')
        return
    env = {**os.environ, 'PYTHONIOENCODING': 'utf-8'}
    env.setdefault('API_BASE_URL', f'http://127.0.0.1:{api_port}')
    children = []

    def stop():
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

    def check_stop():
        if stop_requested is not None and stop_requested():
            raise KeyboardInterrupt

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)
    try:
        check_stop()
        command = [python, '-m', 'uvicorn', 'backend.app:app', '--host', api_host, '--port', str(api_port)]
        if desktop:
            command.extend(['--workers', '1'])
        elif os.getenv('DEV_RELOAD', '').lower() in ('1', 'true'):
            command.append('--reload')
        children.append(subprocess.Popen(command, cwd=BASE_DIR, env=env, **child_options))
        wait_until_ready(children[0], f'http://127.0.0.1:{api_port}/health', '后端', check_stop)
        children.append(subprocess.Popen([python, '-m', 'streamlit', 'run', 'frontend/app.py',
                        '--server.port', str(ui_port), '--server.address', '127.0.0.1',
                        '--server.headless', 'true'], cwd=BASE_DIR, env=env, **child_options))
        ui_url = f'http://127.0.0.1:{ui_port}'
        wait_until_ready(children[1], f'{ui_url}/_stcore/health', '前端', check_stop)
        check_stop()
        message = f'WelMate：{ui_url}  API：http://127.0.0.1:{api_port}/docs'
        print(message, file=sys.stderr if desktop else sys.stdout, flush=True)
        if on_ready is not None:
            on_ready(message, ui_url)
        while all(proc.poll() is None for proc in children):
            check_stop()
            time.sleep(.3)
        raise RuntimeError('前端或后端退出，已停止所有子进程')
    except KeyboardInterrupt:
        pass
    finally:
        stop()


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true', help='检查配置、依赖和端口后退出')
    mode.add_argument('--desktop-worker', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not args.desktop_worker:
        run(check_only=args.check)
        return

    from threading import Event, Thread

    stopped = Event()
    stdin_fd = sys.stdin.fileno()

    def watch_launcher():
        # Closing the pipe also stops the servers if the desktop window crashes.
        try:
            os.read(stdin_fd, 1)
        finally:
            stopped.set()

    def notify_ready(_message, url):
        print(url, flush=True)

    Thread(target=watch_launcher, daemon=True).start()
    run(stop_requested=stopped.is_set, on_ready=notify_ready, desktop=True)


if __name__ == '__main__':
    main()
