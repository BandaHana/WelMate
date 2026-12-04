"""Start or stop the WelMate instance owned by this checkout on macOS/Linux."""

import argparse
import fcntl
import os
from pathlib import Path
import select
import socket
import subprocess
import sys
import time

from main import BASE_DIR, run

RUNTIME = Path('.welmate')
LOCK = RUNTIME / 'instance.lock'
CONTROL = RUNTIME / 'control.sock'
LOG = RUNTIME / 'welmate.log'


def try_lock(file):
    try:
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return False
    return True


def start():
    RUNTIME.mkdir(mode=0o700, exist_ok=True)
    with LOCK.open('a') as lock:
        if not try_lock(lock):
            print('WelMate 已运行或正在启动。')
            return 0

        CONTROL.unlink(missing_ok=True)
        read_fd, write_fd = os.pipe()
        with os.fdopen(read_fd, 'rb', buffering=0) as reader, os.fdopen(write_fd, 'wb') as writer:
            try:
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener, LOG.open('w') as log:
                    listener.bind(str(CONTROL))
                    listener.listen()
                    # The worker keeps the checkout lock after the launching command returns.
                    inherited_fds = (listener.fileno(), lock.fileno(), writer.fileno())
                    process = subprocess.Popen(
                        [sys.executable, '-m', 'scripts.local_service', '_serve', *map(str, inherited_fds)],
                        stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                        start_new_session=True, pass_fds=inherited_fds,
                    )
            except OSError:
                CONTROL.unlink(missing_ok=True)
                raise

            writer.close()
            try:
                ready, _, _ = select.select([reader], [], [], 75)
                message = reader.read(4096) if ready else b''
            except KeyboardInterrupt:
                process.terminate()
                process.wait()
                raise
            if not message:
                if not ready:
                    process.terminate()
                process.wait()
                print(f'启动未完成，请查看 {LOG}。', file=sys.stderr)
                return 1

    print(message.decode('utf-8').strip())
    print(f'运行日志：{LOG}')
    return 0


def serve(listener_fd, lock_fd, ready_fd):
    with socket.socket(fileno=listener_fd) as listener, os.fdopen(ready_fd, 'w', encoding='utf-8') as ready:
        listener.setblocking(False)
        connection = None

        def stop_requested():
            nonlocal connection
            try:
                connection, _ = listener.accept()
            except BlockingIOError:
                return False
            return True

        def on_ready(message, _url):
            ready.write(message)
            ready.close()

        try:
            run(stop_requested=stop_requested, on_ready=on_ready)
        finally:
            listener.close()
            CONTROL.unlink(missing_ok=True)
            os.close(lock_fd)
            if connection is not None:
                connection.close()
    return 0


def stop():
    if not LOCK.exists():
        print('WelMate 未运行。')
        return 0

    with LOCK.open('a') as lock, socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            if try_lock(lock):
                print('WelMate 未运行。')
                return 0
            try:
                client.connect(str(CONTROL))
            except (FileNotFoundError, ConnectionRefusedError):
                time.sleep(.1)
            else:
                break
        else:
            print(f'无法连接 WelMate 启动进程，请查看 {LOG}。', file=sys.stderr)
            return 1

        client.settimeout(15)
        try:
            client.recv(1)
        except ConnectionResetError:
            pass
        except TimeoutError:
            print(f'WelMate 停止超时，请查看 {LOG}。', file=sys.stderr)
            return 1

    print('WelMate 已关闭。')
    return 0


def main():
    os.chdir(BASE_DIR)
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest='action', required=True)
    commands.add_parser('start')
    commands.add_parser('stop')
    worker = commands.add_parser('_serve')
    worker.add_argument('fds', nargs=3, type=int)
    args = parser.parse_args()
    if args.action == 'start':
        return start()
    if args.action == 'stop':
        return stop()
    return serve(*args.fds)


if __name__ == '__main__':
    raise SystemExit(main())
