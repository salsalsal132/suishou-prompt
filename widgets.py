import sys, os, ctypes, ctypes.wintypes as wt, datetime, uuid
from PySide6.QtCore import *
from PySide6.QtWidgets import *
from PySide6.QtGui import *
from PySide6.QtNetwork import QLocalSocket, QLocalServer
import engine as e
import providers
from engine import json, pathlib, threading

U = ctypes.windll.user32
store = (
    pathlib.Path(os.getenv("LOCALAPPDATA", str(pathlib.Path.home())))
    / "SuishouPrompt"
    / "library.json"
)


def box(parent=None, h=False, p=0, g=8):
    b = QHBoxLayout(parent) if h else QVBoxLayout(parent)
    b.setContentsMargins(p, p, p, p)
    b.setSpacing(g)
    return b


def add(b, w, n=0):
    b.addWidget(w, n)
    return w


def line(b):
    r = box(h=True)
    b.addLayout(r)
    return r


def label(b, s, name=""):
    return add(b, QLabel(s, objectName=name))


def btn(b, s, fn, name=""):
    w = add(b, QPushButton(s, objectName=name))
    w.clicked.connect(lambda: fn())
    w.setCursor(Qt.PointingHandCursor)
    return w


def combo(b, items):
    c = add(b, QComboBox())
    c.addItems(list(items))
    return c


def card(b, n):
    f = add(b, QFrame(objectName="paper"), n)
    return box(f, p=14, g=6)


def tap(mod, key):
    import win32api

    for k, flag in [(mod, 0), (key, 0), (key, 2), (mod, 2)]:
        win32api.keybd_event(k, win32api.MapVirtualKey(k, 0), flag, 0)


class Job(QObject):
    status = Signal(str)
    progress = Signal(str)
    result = Signal(str, str)

    def __init__(self, data):
        super().__init__()
        self.data = data
        self.stop = threading.Event()

    def run(self):
        try:
            args = (self.data, self.stop, self.progress.emit)
            text = (
                e.stream(*args, self.status.emit)
                if self.data.get("_model") == "豆包工作模式"
                else e.stream(*args)
            )
            if not self.stop.is_set():
                self.result.emit(text or "", "")
        except Exception as ex:
            msg = "生成未完成，请检查 Codex 登录和网络，或用离线整理"
            if "limit" in str(ex).lower():
                msg = "Codex 额度暂不可用，请稍后再试"
            if isinstance(ex, FileNotFoundError):
                msg = "找不到 Codex，请检查安装"
            if isinstance(ex, providers.ProviderError):
                msg = str(ex)
            elif isinstance(self.data.get("_model"), tuple):
                msg = "API 请求未完成，请检查密钥、模型和网络"
            self.result.emit("", msg)
