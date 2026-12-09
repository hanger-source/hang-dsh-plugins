#!/usr/bin/python
"""GTK 4 + WebKitGTK 6.0 的 DSH 原生 Linux 壳。"""
import os
from pathlib import Path
import signal
import sys
import threading
from urllib.parse import urlsplit

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("WebKit", "6.0")
from gi.repository import Gio, GLib, Gtk, WebKit

from runtime import Runtime


class Desktop(Gtk.Application):
    def __init__(self, smoke=False):
        super().__init__(application_id="com.hanger.DSHDesktop")
        self.smoke = smoke
        self.window = None
        self.origin = None
        self.loaded = False
        self.failed = False
        self.runtime = Runtime(
            lambda url: GLib.idle_add(self.ready, url),
            lambda message: GLib.idle_add(self.error, message),
        )
        self.connect("activate", self.activate_window)
        self.connect("shutdown", lambda *_: self.runtime.stop())

    def activate_window(self, *_):
        if self.window:
            self.window.present()
            return
        self.window = Gtk.ApplicationWindow(application=self, title="DeepSeek Harness")
        self.window.set_default_size(1200, 820)
        self.window.set_titlebar(Gtk.HeaderBar())
        self.message = Gtk.Label(label="正在启动 DeepSeek Harness…", wrap=True, selectable=True)
        self.message.set_margin_start(32)
        self.message.set_margin_end(32)
        self.window.set_child(self.message)
        self.window.present()
        threading.Thread(target=self.runtime.start, daemon=True).start()
        GLib.timeout_add_seconds(90, self.startup_timeout)

    def startup_timeout(self):
        if not self.loaded and not self.failed:
            self.error(f"DSH 启动超时。日志：{self.runtime.log_path}")
        return GLib.SOURCE_REMOVE

    def error(self, message):
        self.failed = True
        print(message, file=sys.stderr, flush=True)
        self.message.set_text(message)
        self.window.set_child(self.message)
        if self.smoke:
            self.quit()
        return GLib.SOURCE_REMOVE

    def ready(self, url):
        if self.failed:
            return GLib.SOURCE_REMOVE
        self.origin = urlsplit(url)[:2]
        cache = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "dsh-desktop/webkit"
        session = WebKit.NetworkSession.new(str(self.runtime.data / "webkit"), str(cache))
        self.web = WebKit.WebView(network_session=session)
        self.web.connect("decide-policy", self.decide_policy)
        self.web.connect("load-changed", self.load_changed)
        self.web.connect("load-failed", self.load_failed)
        self.web.connect("web-process-terminated", lambda *_: self.error("页面进程退出，请重新启动 DSH Desktop。"))
        self.window.set_child(self.web)
        self.web.load_uri(url)
        return GLib.SOURCE_REMOVE

    def decide_policy(self, web, decision, kind):
        if kind not in (WebKit.PolicyDecisionType.NAVIGATION_ACTION, WebKit.PolicyDecisionType.NEW_WINDOW_ACTION):
            return False
        uri = decision.get_navigation_action().get_request().get_uri()
        parts = urlsplit(uri)
        if parts[:2] == self.origin:
            if kind == WebKit.PolicyDecisionType.NEW_WINDOW_ACTION:
                decision.ignore()
                web.load_uri(uri)
                return True
            return False
        decision.ignore()
        if parts.scheme in ("https", "http", "mailto"):
            try:
                Gio.AppInfo.launch_default_for_uri(uri, None)
            except GLib.Error as error:
                print(f"无法打开外部链接：{error}", file=sys.stderr)
        return True

    def load_failed(self, web, event, uri, error):
        self.error(f"无法载入 DSH 页面：{error.message}")
        return True

    def load_changed(self, web, event):
        if event != WebKit.LoadEvent.FINISHED or self.failed:
            return
        self.loaded = True
        if self.smoke:
            GLib.timeout_add_seconds(5, self.check_page)

    def check_page(self):
        self.web.evaluate_javascript(
            "JSON.stringify({text:document.body.innerText, html:document.documentElement.outerHTML})",
            -1, None, None, None, self.checked_page, None,
        )
        return GLib.SOURCE_REMOVE

    def checked_page(self, web, result, _):
        import json
        try:
            value = json.loads(web.evaluate_javascript_finish(result).to_string())
            if len(value["text"].strip()) < 20:
                raise RuntimeError("页面没有渲染可见内容")
            if "@hanger" in value["html"]:
                raise RuntimeError("页面含有额外绑定的 Hang 插件")
            print("DSH_DESKTOP_SMOKE_OK", flush=True)
        except Exception as error:
            self.failed = True
            print(f"页面验收失败：{error}", file=sys.stderr, flush=True)
        self.quit()


if __name__ == "__main__":
    smoke = "--smoke-test" in sys.argv
    app = Desktop(smoke)
    for sig in (signal.SIGINT, signal.SIGTERM):
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, sig, lambda: (app.quit(), False)[1])
    status = app.run([sys.argv[0]])
    sys.exit(1 if app.failed else status)
