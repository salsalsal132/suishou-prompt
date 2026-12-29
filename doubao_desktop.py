"""Desktop adapter for the visible Doubao work editor on Windows."""

import os, re, secrets, threading, time, ctypes
import win32api, win32con, win32gui, win32process, win32clipboard
from providers import ProviderError

NAME = "豆包工作模式"
LOCK = threading.Lock()
DOC, TEXT, BUTTON = 50030, 50020, 50000
EDITOR = "input-engine-container"
GUID = "{ff48dba4-60ef-4201-aa87-54103eef594e}"


def client():
    import comtypes.client as cc

    api = cc.GetModule("UIAutomationCore.dll")
    return cc.CreateObject(GUID, interface=api.IUIAutomation)


def matches(h):
    if not win32gui.IsWindow(h):
        return False
    pid = win32process.GetWindowThreadProcessId(h)[1]
    try:
        handle = win32api.OpenProcess(0x1000, False, pid)
        buf = ctypes.create_unicode_buffer(32768)
        n = ctypes.c_ulong(len(buf))
        ok = ctypes.windll.kernel32.QueryFullProcessImageNameW(
            int(handle), 0, buf, ctypes.byref(n)
        )
        return bool(ok and os.path.basename(buf.value).lower() == "doubao.exe")
    except Exception:
        return False


def find():
    hits = []

    def visit(h, _):
        if (
            win32gui.IsWindowVisible(h)
            and "豆包" in win32gui.GetWindowText(h)
            and matches(h)
        ):
            hits.append(h)

    win32gui.EnumWindows(visit, None)
    if len(hits) > 1:
        raise ProviderError("检测到多个豆包窗口，请只保留一个主窗口。")
    return hits[0] if hits else None


def pause(stop, t):
    if stop.wait(t):
        raise ProviderError("已停止读取豆包")


def focus(h, stop):
    if stop.is_set() or win32gui.GetForegroundWindow() != h or not matches(h):
        raise ProviderError("豆包窗口失去焦点，已暂停操作。请检查草稿后重试。")
    if any(win32api.GetAsyncKeyState(k) & 32768 for k in (16, 17, 18, 91, 92)):
        raise ProviderError("请松开修饰键后重试。")


def hot(h, stop, vk, ctrl=False):
    focus(h, stop)
    if ctrl:
        win32api.keybd_event(17, 0, 0, 0)
    try:
        win32api.keybd_event(vk, 0, 0, 0)
        win32api.keybd_event(vk, 0, 2, 0)
    finally:
        if ctrl:
            win32api.keybd_event(17, 0, 2, 0)


def snapshot(ui, h):
    root = ui.ElementFromHandle(h)
    doc = root.FindFirst(4, ui.CreatePropertyCondition(30003, DOC))
    if not doc:
        return None
    cache = ui.CreateCacheRequest()
    for prop in (30003, 30005, 30011):
        cache.AddProperty(prop)
    items = doc.FindAllBuildCache(4, ui.CreateTrueCondition(), cache)
    names = []
    typed = []
    editor = None
    new = None
    for i in range(items.Length):
        el = items.GetElement(i)
        if el.CachedAutomationId == EDITOR:
            editor = el
        if el.CachedControlType in (TEXT, BUTTON):
            name = el.CachedName
            if name:
                names.append(name)
            if editor is not None and el.CachedControlType == TEXT and name:
                typed.append(name)
            if name and name.startswith("新工作任务") and "新对话" not in name:
                new = el
    return names, editor, new, typed


def home(names):
    return (
        "豆包工作，让 AI 帮你干活" in names and "工作" in names and "按需确认" in names
    )


def click_editor(h, editor, stop):
    focus(h, stop)
    r = editor.CurrentBoundingRectangle
    pt = ((r.left + r.right) // 2, r.top + 23)
    if (
        r.bottom - r.top < 45
        or win32gui.GetAncestor(win32gui.WindowFromPoint(pt), 2) != h
    ):
        raise ProviderError("豆包输入框不可见或被遮挡，请展开窗口后重试。")
    win32api.SetCursorPos(pt)
    focus(h, stop)
    win32api.mouse_event(2, 0, 0, 0, 0)
    win32api.mouse_event(4, 0, 0, 0, 0)


def paste(h, stop, message):
    focus(h, stop)
    win32clipboard.OpenClipboard()
    try:
        win32clipboard.EmptyClipboard()
        win32clipboard.SetClipboardText(message, win32con.CF_UNICODETEXT)

    finally:
        win32clipboard.CloseClipboard()
    pause(stop, 0.12)
    win32clipboard.OpenClipboard()
    try:
        actual = win32clipboard.GetClipboardData(win32con.CF_UNICODETEXT)
    finally:
        win32clipboard.CloseClipboard()
    if actual != message:
        raise ProviderError("剪贴板已变化，未发送")
    hot(h, stop, 86, True)


def unpack(names, nonce):
    raw = "\n".join(names)

    def mark(prefix):
        return list(
            re.finditer(
                r"(?im)^[ \t]*" + prefix + r"\s*" + re.escape(nonce) + r"[ \t]*\r?$",
                raw,
            )
        )

    start, end = mark("SSBEGIN"), mark("SSEND")
    if len(start) != 1 or len(end) != 1 or end[0].start() < start[0].end():
        return None
    result = raw[start[0].end() : end[0].start()].strip()
    if result and nonce not in result:
        return result


def read(ui, h):
    from comtypes import COMError

    try:
        return snapshot(ui, h)
    except (COMError, ValueError):
        return None


def run(system, prompt, stop, progress):
    if not LOCK.acquire(False):
        raise ProviderError("豆包正在处理上一条请求，请稍后再试。")
    try:
        import comtypes

        comtypes.CoInitialize()
        try:
            return automate(system, prompt, stop, progress)
        finally:
            comtypes.CoUninitialize()
    except ProviderError:
        raise
    except Exception as ex:
        raise ProviderError(
            "豆包桌面连接失败（"
            + type(ex).__name__
            + " L"
            + str(__import__("traceback").extract_tb(ex.__traceback__)[-1].lineno)
            + "），请打开豆包工作页后重试。"
        ) from None
    finally:
        LOCK.release()


def automate(system, prompt, stop, progress):
    nonce = secrets.token_hex(5).upper()
    message = (
        f"随手提示任务 {nonce}。仅做文字处理，绝对不要使用任何工具、技能、电脑、文件或联网。"
        f"{system}\n{prompt}\n"
        f"交付格式要求：只输出纯文本，首行是 SSBEGIN 紧接编号 {nonce}，末行是 SSEND 紧接编号 {nonce}，"
        "两处前缀与编号之间都不留空格。中间是完整结果。不要引用本条消息，不要用代码围栏。"
    )
    if len(message) > 6000:
        raise ProviderError("豆包桌面模式请缩短输入和上下文至 6000 字以内。")
    ui = client()
    h = find()
    if not h:
        import subprocess

        os_path = os.path.join(os.environ["SystemRoot"], "explorer.exe")
        subprocess.Popen([os_path, r"shell:AppsFolder\Doubao.ChatApp"])
        for _ in range(40):
            pause(stop, 0.5)
            h = find()
            if h:
                break
    if not h:
        raise ProviderError("没有找到豆包 Windows 客户端，请先安装并登录。")
    if win32gui.IsIconic(h):
        win32gui.ShowWindow(h, 9)
    if win32gui.GetForegroundWindow() != h:
        win32gui.SetForegroundWindow(h)
    pause(stop, 0.65)
    progress("正在确认豆包工作页…")
    data = read(ui, h)
    if not data:
        raise ProviderError("未检测到豆包页面，请先打开豆包并登录。")
    if not home(data[0]):
        if not any(s.startswith("新工作任务") for s in data[0]):
            raise ProviderError("请先在豆包切换到「工作」界面。")
        if data[2]:
            r = data[2].CurrentBoundingRectangle
            pt = ((r.left + r.right) // 2, (r.top + r.bottom) // 2)
            focus(h, stop)
            if (
                r.right > r.left
                and win32gui.GetAncestor(win32gui.WindowFromPoint(pt), 2) == h
            ):
                win32api.SetCursorPos(pt)
                pause(stop, 0.15)
                focus(h, stop)
                win32api.mouse_event(2, 0, 0, 0, 0)
                win32api.mouse_event(4, 0, 0, 0, 0)
            else:
                hot(h, stop, 78, True)
        else:
            hot(h, stop, 78, True)
    until = time.monotonic() + 75
    while time.monotonic() < until:
        pause(stop, 0.5)
        focus(h, stop)
        data = read(ui, h)
        if data and home(data[0]) and data[1]:
            if any(s.startswith("发消息或创建任务") for s in data[0]):
                break
            raise ProviderError(
                "当前工作页可能有未发送草稿，已保留，请手动新建空白工作任务。"
            )
    else:
        raise ProviderError(
            "未确认空白工作页，请切到豆包「新工作任务」并选择按需确认。"
        )
    click_editor(h, data[1], stop)
    pause(stop, 0.3)
    paste(h, stop, message)
    progress("正在校验豆包输入框…")
    for _ in range(12):
        pause(stop, 0.35)
        focus(h, stop)
        data = read(ui, h)
        if not data:
            continue
        if not home(data[0]):
            raise ProviderError("工作页面发生变化，未发送。")
        if "".join(message.split()) in "".join("".join(data[3]).split()):
            break
    else:
        raise ProviderError("无法确认粘贴内容，未发送，请检查豆包草稿。")
    if stop.is_set():
        return
    hot(h, stop, 13)
    pause(stop, 1)
    progress("已提交豆包，等待带本次编号的完整回答…")
    until = time.monotonic() + 200
    while time.monotonic() < until:
        pause(stop, 1)
        if not matches(h):
            raise ProviderError("豆包窗口已关闭。")
        data = read(ui, h)
        if data:
            result = unpack(data[0], nonce)
            if result:
                return result
    raise ProviderError("未读取到完整回答，请查看豆包任务。为避免重复，未自动重发。")
