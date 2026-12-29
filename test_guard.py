import studio as s, workspace as x
from unittest.mock import patch
from pathlib import Path
import tempfile

temp = tempfile.TemporaryDirectory()
s.store = Path(temp.name) / "test.json"

a = s.QApplication([])
tr = s.ChineseMenu(a)
a.installEventFilter(tr)
w = s.Studio()
w.show()
m = w.src.createStandardContextMenu()
m.show()
a.processEvents()
assert any("粘贴" in act.text() for act in m.actions())
m.hide()


def check():
    d = a.activeModalWidget()
    d.reject()


s.QTimer.singleShot(250, check)
w.questions(
    dict(
        summary="请补充网站用途和交付要求。",
        confirmed=["个人网站", "移动端适配"],
        missing=["页面内容", "交付方式"],
        questions=[
            dict(q=k, choices=["示例一", "示例二"])
            for k in ["要展示哪些内容？", "想要什么设计风格？", "需要交付哪些文件？"]
        ],
    )
)


class Clip:
    value = ""
    seq = 1

    def text(self):
        return self.value

    def setText(self, value):
        self.value = value
        self.seq += 1


clip = Clip()
origin = (100, 200, "test")
w.out.setPlainText("new")
w.foreground = lambda: origin
keys = []


def tap(mod, k):
    keys.append(k)
    if k == 67:
        clip.setText(value)


with (
    patch.object(x.win32gui, "IsWindow", return_value=True),
    patch.object(x.win32gui, "GetWindowText", return_value="test"),
    patch.object(x.win32process, "GetWindowThreadProcessId", return_value=(1, 200)),
    patch.object(x.win32gui, "SetForegroundWindow"),
    patch.object(x.win32gui, "IsIconic", return_value=False),
    patch.object(x.QApplication, "clipboard", return_value=clip),
    patch.object(x.QMessageBox, "question", return_value=x.QMessageBox.Yes),
    patch.object(x.U, "GetClipboardSequenceNumber", lambda: clip.seq),
    patch.object(x, "tap", tap),
):
    for value in ["changed", "old"]:
        keys.clear()
        w.set_origin(origin, "old")
        assert not w.return_ready() and not w.return_btn.isEnabled()
        w.putback()
        assert not keys, "Stale output must not be pasted"
        w.src.setPlainText("old")
        w.commit({"精简": "new"})
        assert w.return_ready()
        w.src.appendPlainText("edited")
        assert not w.return_ready()
        w.putback()
        assert not keys, "Edited source must invalidate old output"
        w.src.setPlainText("old")
        w.putback()
        loop = s.QEventLoop()
        s.QTimer.singleShot(700, loop.quit)
        loop.exec()
        assert keys == ([67, 86] if value == "old" else [67]), keys
w.finish()
print("OK")
