import studio as s, tempfile, time
from pathlib import Path

app = s.QApplication([])
app.setQuitOnLastWindowClosed(False)
app.setStyle("Fusion")
temp = tempfile.TemporaryDirectory()
s.store = Path(temp.name) / "test.json"
w = s.Studio()
w.show()
w.example()
w.offline()
w.favorite()
assert w.rows[0]["star"]
w.context = "old"
w.projects["复习"] = {"memory": "学生"}
w.project_select.addItem("复习")
w.project_select.setCurrentText("复习")
assert not w.context and w.items.count() == 0 and w.background() == "项目资料：学生"


def click(name):
    d = app.activeModalWidget()
    next(b for b in d.findChildren(s.QPushButton) if b.text() == name).click()


def fill():
    for f in app.activeModalWidget().findChildren(s.QPlainTextEdit):
        f.setPlainText("测试")
    click("插入到原话")


def use():
    s.QTimer.singleShot(50, fill)
    click("填写并追加到原话")


s.QTimer.singleShot(50, use)
w.templates()
assert "测试" in w.src.toPlainText() and "{{" not in w.src.toPlainText()
w.offline()
w.stylebox.setCurrentText("详细")
s.QTimer.singleShot(50, lambda: click("记录反馈"))
w.feedback()
s.QTimer.singleShot(50, lambda: click("确认并追加到项目"))
w.learn()
assert w.project()["default"] == "详细"
w.model.setCurrentText("Codex 默认")
w.src.setPlainText("简述卷积。")
w.out.setPlainText("用一句话说明卷积，举一个图像例子。")


def respond(data, stop, emit):
    emit("测试")
    return data["prompt"] + " 模拟"


if "--real" not in s.sys.argv:
    s.e.stream = respond
ok = []


def monitor():
    d = app.activeModalWidget()
    if not d:
        return
    if len([l for l in d.findChildren(s.QLabel) if "已完成" in l.text()]) == 2:
        texts = [x.toPlainText() for x in d.findChildren(s.QPlainTextEdit)]
        print("compare", list(map(len, texts)), flush=True)
        ok.append(True)
        d.accept()


timer = s.QTimer()
timer.timeout.connect(monitor)
timer.start(200)
s.QTimer.singleShot(100, lambda: click("开始对比"))
s.QTimer.singleShot(
    100000,
    lambda: app.activeModalWidget().reject() if app.activeModalWidget() else None,
)
w.compare()
timer.stop()
assert ok
w.theme()
w.commit({"精简": "第一版", "专业": "第二版", "详细": "第三版"})
w.resize(996, 710)
app.processEvents()
w.grab().save("dark3.png")
assert s.store.exists()
w.finish()
print("OK", flush=True)
