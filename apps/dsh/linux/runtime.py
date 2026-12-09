"""管理本窗口独占的官方 DSH 进程，不装配额外插件。"""
import os
from pathlib import Path
import re
import signal
import subprocess
import threading
from urllib.parse import urlsplit


class Runtime:
    def __init__(self, ready, failed):
        self.ready = ready
        self.failed = failed
        self.process = None
        self.stopping = False
        self.lock = threading.Lock()
        self.state = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "dsh-desktop"
        self.data = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "dsh-desktop"
        self.log_path = self.state / "server.log"
        self.log = None

    def start(self):
        try:
            self.state.mkdir(parents=True, exist_ok=True, mode=0o700)
            self.data.mkdir(parents=True, exist_ok=True, mode=0o700)
            self.log = self.log_path.open("w", encoding="utf-8")
            self.log_path.chmod(0o600)
            root = Path(__file__).resolve().parent
            node_bin = root / "node/bin"
            cli = root / "runtime/node_modules/@deepseek-ai/dsh/lib/bin.js"
            env = {**os.environ, "DSH_HOME": str(self.data / "dsh"),
                   "PATH": str(node_bin) + os.pathsep + os.environ["PATH"]}
            # 端口 0 由系统分配，绝不接管用户的现有 DSH 服务。
            with self.lock:
                if self.stopping:
                    return
                self.process = subprocess.Popen(
                    [str(node_bin / "node"), str(cli), "--profile", "web", "--no-open", "--port", "0"],
                    cwd=self.data, env=env, stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT, text=True, start_new_session=True,
                )
            announced = False
            for line in self.process.stdout:
                # 只把启动令牌交给 WebKit，不将凭据写入日志。
                self.log.write(re.sub(r"([?&]token=)[^\s&]+", r"\1<redacted>", line))
                self.log.flush()
                match = re.search(r"http://127\.0\.0\.1:\d+/\?token=[^\s]+", line)
                if not announced and match:
                    url = match.group(0)
                    parts = urlsplit(url)
                    if parts.hostname == "127.0.0.1" and parts.port:
                        announced = True
                        self.ready(url)
            code = self.process.wait()
            if not self.stopping:
                self.failed(f"DSH 服务已退出（{code}）。日志：{self.log_path}")
        except Exception as error:
            if not self.stopping:
                self.failed(f"无法启动 DSH：{error}\n日志：{self.log_path}")
        finally:
            if self.log:
                self.log.close()

    def stop(self):
        with self.lock:
            self.stopping = True
            child = self.process
        if child is None:
            return
        # 包括 DSH 创建的子进程；不碰其他实例。父进程提前退出也清理其进程组。
        try:
            os.killpg(child.pid, signal.SIGTERM)
            child.wait(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGKILL)
            child.wait()
        except ProcessLookupError:
            pass
