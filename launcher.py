"""Desktop launcher for WelMate. Run with Python 3 and Tkinter."""

import json
import os
from pathlib import Path
from queue import Empty, SimpleQueue
import shutil
import subprocess
import sys
from tempfile import NamedTemporaryFile
from threading import Thread
import webbrowser

try:
    import tkinter as tk
    from tkinter import ttk
except ImportError:
    raise SystemExit('缺少 Tkinter。请使用自带 Tcl/Tk 的 Python，或安装 Linux 发行版的 Tkinter 软件包。') from None

ROOT = Path(__file__).resolve().parent
KEY_FIELDS = {
    'DEEPSEEK_API_KEY': 'DeepSeek',
    'ZHIPU_API_KEY': '智谱 GLM',
    'MOONSHOT_API_KEY': 'Kimi',
    'DASHSCOPE_API_KEY': '通义千问 Qwen',
    'TUSHARE_TOKEN': 'Tushare Token',
}
WINDOW_FLAGS = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0


def settings_directory():
    if os.name == 'nt':
        base = Path(os.environ.get('LOCALAPPDATA') or Path.home() / 'AppData' / 'Local')
    elif sys.platform == 'darwin':
        base = Path.home() / 'Library' / 'Application Support'
    else:
        config_home = Path(os.environ.get('XDG_CONFIG_HOME', ''))
        base = config_home if config_home.is_absolute() else Path.home() / '.config'
    return base / 'WelMate'


def read_keys(path):
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return {}
    if not isinstance(data, dict):
        raise ValueError('密钥配置格式无效。')
    keys = {key: data[key] for key in KEY_FIELDS if key in data}
    validate_keys(keys)
    return keys


def validate_keys(keys):
    for key, value in keys.items():
        if not isinstance(value, str) or any(char in value for char in '\0\r\n'):
            raise ValueError(f'{KEY_FIELDS[key]} 的密钥应为单行文本。')


def write_keys(path, keys):
    validate_keys(keys)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as output:
            temporary = Path(output.name)
            json.dump(keys, output, ensure_ascii=False, indent=2)
            output.write('\n')
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def read_worker_url(output, events):
    with output:
        url = output.readline().strip()
        if url:
            events.put(url)


class Launcher:
    def __init__(self, window, config_dir):
        self.window = window
        self.keys_path = config_dir / 'api-keys.json'
        self.log_path = config_dir / 'launcher.log'
        self.python = ROOT / ('.venv/Scripts/python.exe' if os.name == 'nt' else '.venv/bin/python')
        self.process = None
        self.phase = 'idle'
        self.closing = False
        self.url = ''
        self.status = tk.StringVar(value='未运行')
        self.address = tk.StringVar(value='')
        self.settings_status = tk.StringVar()
        self.show_keys = tk.BooleanVar()

        window.title('WelMate 财伴启动器')
        window.minsize(510, 420)
        window.protocol('WM_DELETE_WINDOW', self.close)
        frame = ttk.Frame(window, padding=20)
        frame.pack(fill='both', expand=True)

        service = ttk.LabelFrame(frame, text='本地服务', padding=12)
        service.pack(fill='x')
        ttk.Label(service, textvariable=self.status, wraplength=430).pack(anchor='w')
        ttk.Label(service, textvariable=self.address).pack(anchor='w')
        actions = ttk.Frame(service)
        actions.pack(fill='x', pady=(8, 0))
        self.start_button = ttk.Button(actions, text='启动', command=self.start)
        self.stop_button = ttk.Button(actions, text='关闭服务', command=self.stop)
        self.open_button = ttk.Button(actions, text='打开财伴', command=lambda: webbrowser.open(self.url))
        for button in (self.start_button, self.stop_button, self.open_button):
            button.pack(side='left', padx=(0, 8))

        settings = ttk.LabelFrame(frame, text='API Key 设置', padding=12)
        settings.pack(fill='x', pady=(14, 0))
        settings.columnconfigure(1, weight=1)
        try:
            saved = read_keys(self.keys_path)
        except (OSError, ValueError):
            saved = {}
            self.settings_status.set('无法读取本机密钥配置。可以重新填写后保存。')
        self.entries = {}
        for row, (key, label) in enumerate(KEY_FIELDS.items()):
            ttk.Label(settings, text=label).grid(row=row, column=0, sticky='w', padx=(0, 12), pady=3)
            entry = ttk.Entry(settings, show='*')
            entry.insert(0, saved.get(key, ''))
            entry.grid(row=row, column=1, sticky='ew', pady=3)
            self.entries[key] = entry

        options = ttk.Frame(settings)
        options.grid(row=len(KEY_FIELDS), columnspan=2, sticky='ew', pady=(10, 4))
        ttk.Checkbutton(options, text='显示密钥', variable=self.show_keys, command=self.toggle_keys).pack(side='left')
        ttk.Button(options, text='保存到本机', command=self.save).pack(side='right')
        ttk.Label(settings, text='可留空。保存后在下次启动时生效。').grid(
            row=len(KEY_FIELDS) + 1, columnspan=2, sticky='w',
        )
        ttk.Label(settings, textvariable=self.settings_status, wraplength=430).grid(
            row=len(KEY_FIELDS) + 2, columnspan=2, sticky='w',
        )
        self.update_buttons()
        self.window.after(150, self.poll)

    def toggle_keys(self):
        for entry in self.entries.values():
            entry.configure(show='' if self.show_keys.get() else '*')

    def save(self):
        keys = {key: entry.get().strip() for key, entry in self.entries.items()}
        try:
            write_keys(self.keys_path, {key: value for key, value in keys.items() if value})
        except ValueError as error:
            self.settings_status.set(str(error))
        except OSError:
            self.settings_status.set(f'保存失败，请检查本机目录权限。\n{self.keys_path.parent}')
        else:
            self.settings_status.set('已保存到本机。')

    def update_buttons(self):
        self.start_button.configure(state='normal' if self.phase == 'idle' else 'disabled')
        self.stop_button.configure(state='disabled' if self.phase in ('idle', 'stopping') else 'normal')
        self.open_button.configure(state='normal' if self.phase == 'running' else 'disabled')

    def start(self):
        if self.process is not None:
            return
        try:
            self.keys = read_keys(self.keys_path)
        except (OSError, ValueError):
            self.status.set('无法读取密钥配置。请核对后重新保存。')
            return
        try:
            self.log_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            uv = shutil.which('uv')
            if uv is not None:
                with self.log_path.open('a', encoding='utf-8') as log:
                    self.process = subprocess.Popen(
                        [uv, 'sync', '--frozen'], cwd=ROOT, stdin=subprocess.DEVNULL,
                        stdout=log, stderr=subprocess.STDOUT, creationflags=WINDOW_FLAGS,
                        env={key: val for key, val in os.environ.items() if key not in KEY_FIELDS},
                    )
                self.phase = 'installing'
                self.status.set('正在检查项目依赖…')
            elif self.python.is_file():
                self.start_worker()
            else:
                self.status.set('首次启动需要 uv 来安装依赖。请安装 uv 后重试。')
        except OSError:
            self.status.set(f'启动失败。日志在 {self.log_path}')
        self.update_buttons()

    def start_worker(self):
        with self.log_path.open('a', encoding='utf-8') as log:
            self.process = subprocess.Popen(
                [str(self.python), str(ROOT / 'main.py'), '--desktop-worker'], cwd=ROOT,
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log, creationflags=WINDOW_FLAGS,
                env={**os.environ, **self.keys, 'PYTHONIOENCODING': 'utf-8'},
                text=True, encoding='utf-8',
            )
        self.events = SimpleQueue()
        Thread(target=read_worker_url, args=(self.process.stdout, self.events), daemon=True).start()
        self.keys.clear()
        self.phase = 'starting'
        self.status.set('正在启动前后端…')

    def stop(self):
        if self.process is None or self.phase == 'stopping':
            return
        self.status.set('正在关闭…')
        if self.process.stdin is not None:
            self.process.stdin.close()
        elif self.process.poll() is None:
            self.process.terminate()
        self.phase = 'stopping'
        self.update_buttons()

    def close(self):
        self.closing = True
        if self.process is None:
            self.window.destroy()
        else:
            self.stop()

    def poll(self):
        if self.process is not None:
            result = self.process.poll()
            if result is not None:
                finished_phase = self.phase
                if self.process.stdin is not None:
                    self.process.stdin.close()
                self.process = None
                self.phase = 'idle'
                self.url = ''
                self.address.set('')
                if self.closing:
                    self.window.destroy()
                    return
                if finished_phase == 'installing' and result == 0:
                    try:
                        self.start_worker()
                    except OSError:
                        self.status.set(f'启动失败。日志在 {self.log_path}')
                elif finished_phase == 'stopping' or result == 0:
                    self.status.set('已关闭')
                else:
                    self.status.set(f'服务未能运行。日志在 {self.log_path}')
                self.update_buttons()
            elif self.phase == 'starting':
                try:
                    url = self.events.get_nowait()
                except Empty:
                    pass
                else:
                    self.url = url
                    self.address.set(url)
                    self.phase = 'running'
                    self.status.set('正在运行')
                    self.update_buttons()
        self.window.after(150, self.poll)


def main():
    try:
        window = tk.Tk()
    except tk.TclError as error:
        raise SystemExit(f'无法打开桌面窗口：{error}') from None
    Launcher(window, settings_directory())
    window.mainloop()


if __name__ == '__main__':
    main()
