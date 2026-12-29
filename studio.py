from widgets import *
from workspace import Workspace, models, scrolling


class ChineseMenu(QObject):
    words = {
        "Undo": "撤销",
        "Redo": "重做",
        "Cut": "剪切",
        "Copy": "复制",
        "Paste": "粘贴",
        "Delete": "删除",
        "Select All": "全选",
        "OK": "确定",
        "Yes": "是",
        "No": "否",
        "Cancel": "取消",
    }

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Show:
            if isinstance(obj, QMenu):
                for action in obj.actions():
                    name, sep, key = action.text().partition("\t")
                    name = name.replace("&", "")
                    if name in self.words:
                        action.setText(self.words[name] + sep + key)
            elif isinstance(obj, QMessageBox):
                for button in obj.buttons():
                    name = button.text().replace("&", "")
                    if name in self.words:
                        button.setText(self.words[name])
        return False


class Keys(QAbstractNativeEventFilter):
    def __init__(self, w):
        super().__init__()
        self.w = w
        self.ok = [
            i for i, m in [(1, 1), (2, 3)] if U.RegisterHotKey(None, i, m | 0x4000, 81)
        ]

    def nativeEventFilter(self, t, msg):
        if bytes(t).startswith(b"windows"):
            m = wt.MSG.from_address(int(msg))
            if m.message == 0x312 and m.wParam in self.ok:
                QTimer.singleShot(0, self.w.open if m.wParam == 1 else self.w.capture)
                return True, 0
        return False, 0


class Orb(QPushButton):
    def __init__(self, w):
        super().__init__("✦")
        self.w = w
        self.setWindowFlags(
            Qt.Tool
            | Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(48, 48)
        self.setMask(QRegion(0, 0, 48, 48, QRegion.Ellipse))
        self.setStyleSheet(
            "QPushButton{background:#6554df;color:white;font:26px 'Segoe UI Symbol';border:0} QPushButton:hover{background:#4934bc}"
        )
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("打开随手提示 · 拖动调整位置 · 右键隐藏")
        rect = QApplication.primaryScreen().availableGeometry()
        self.move(rect.right() - 56, rect.center().y())

    def mousePressEvent(self, event):
        self.start = event.globalPosition().toPoint()
        self.origin = self.pos()

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.LeftButton:
            self.move(self.origin + event.globalPosition().toPoint() - self.start)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.RightButton:
            self.w.opts["ball"] = False
            self.w.save()
            self.hide()
        elif (event.globalPosition().toPoint() - self.start).manhattanLength() < 5:
            self.w.open()


class Studio(Workspace, QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("随手提示 3.2  ·  提示词工作台")
        self.resize(
            1140,
            min(864, QApplication.primaryScreen().availableGeometry().height() - 56),
        )
        self.setMinimumSize(985, 675)
        self.job = None
        self.rows = []
        self.opts = dict(
            dark=False,
            auto=False,
            hide=False,
            ball=True,
            history=True,
            pref="",
            instant=False,
        )
        self.broken = False
        if store.exists():
            try:
                state = json.loads(store.read_text("utf8"))
                self.opts.update(state["options"])
                self.rows = state["rows"]
            except Exception:
                self.broken = True
        self.init_projects()
        self.current = None
        self.versions = {}
        self.index = ""
        main = box(self, True, g=0)
        side = add(main, QFrame(objectName="side"))
        side.setFixedWidth(238)
        s = box(side, p=14, g=10)
        label(s, "✦  随手提示", "brand")
        btn(s, "＋   新建提示词", self.new, "go")
        self.project_bar(s)
        self.find = add(s, QLineEdit(placeholderText="搜索原话或提示词"))
        self.filter = add(s, QTabBar())
        self.filter.setDrawBase(False)
        self.filter.addTab("历史记录")
        self.filter.addTab("收藏夹")
        self.items = add(s, QListWidget(), 1)
        self.items.itemClicked.connect(self.load)
        self.find.textChanged.connect(self.refresh)
        self.filter.currentChanged.connect(self.refresh)
        row = line(s)
        btn(row, "删除选中", self.remove, "sub")
        btn(row, "学习偏好", self.learn, "soft")
        label(s, "Alt + Q    唤出窗口\nCtrl + Alt + Q    提取选文", "muted")
        row = line(s)
        btn(row, "偏好与设置", self.settings)
        btn(row, "退出", QApplication.quit, "sub")
        right = box(p=18, g=10)
        main.addLayout(right, 1)
        bar = line(right)
        label(bar, "提示词工作台", "title")
        label(bar, "   3.2", "badge")
        bar.addStretch()
        label(bar, "生成模型", "muted")
        self.model = combo(
            bar, ["Codex 默认", "豆包工作模式", "DeepSeek API", "豆包 API"] + models
        )
        self.model.setCurrentText(self.opts.get("model", "Codex 默认"))
        self.model.currentTextChanged.connect(self.set_model)
        self.api_btn = btn(bar, "API 设置", self.api_settings, "soft")
        btn(bar, "明暗", self.theme)
        btn(bar, "收起", self.hide)
        src = card(right, 4)
        bar = line(src)
        label(bar, "01   说说你的需求", "head")
        bar.addStretch()
        self.context_btn = btn(bar, "＋ 上下文", self.context_dialog, "soft")
        self.template_btn = btn(bar, "模板库", self.templates, "soft")
        self.sample = btn(bar, "试试示例", self.example, "sub")
        self.voice = btn(bar, "语音输入", self.dictate, "soft")
        self.src = add(
            src,
            QPlainTextEdit(
                placeholderText="用平时说话的方式写就好，也可以粘贴一段草稿…"
            ),
            1,
        )
        self.src.setMinimumHeight(52)
        bar = line(src)
        label(bar, "场景", "muted")
        self.kind = combo(bar, e.rules)
        label(bar, "写给", "muted")
        self.target = combo(bar, e.targets)
        self.target.setToolTip("调整提示词写法，生成服务在窗口顶部选择")
        label(bar, "版本", "muted")
        self.stylebox = combo(bar, e.styles)
        self.stylebox.setCurrentText(self.project().get("default", "精简"))
        bar.addStretch()
        self.local = btn(bar, "离线整理", self.offline)
        bar = line(right)
        self.check = btn(bar, "检查需求与追问", lambda: self.start("check"), "soft")
        self.multi = btn(bar, "生成三个版本", lambda: self.start("multi"))
        self.counter = label(bar, "0 字", "muted")
        self.src.textChanged.connect(
            lambda: self.counter.setText(str(len(self.src.toPlainText())) + " 字")
        )
        bar.addStretch()
        self.go = btn(bar, "直接生成   Ctrl + Enter", lambda: self.start("one"), "go")
        out = card(right, 6)
        bar = line(out)
        label(bar, "02   优化结果", "head")
        self.tabs = add(bar, QTabBar())
        self.tabs.setDrawBase(False)
        self.tabs.currentChanged.connect(self.switch)
        bar.addStretch()
        self.compare_btn = btn(bar, "对比回答", self.compare, "soft")
        self.star = btn(bar, "☆ 收藏", self.favorite)
        self.copybtn = btn(bar, "复制提示词", self.copy, "soft")
        self.out = add(
            out,
            QPlainTextEdit(
                placeholderText="生成后可以在这里直接编辑，或在下方告诉我怎么改。"
            ),
            1,
        )
        self.out.setMinimumHeight(70)
        bar = line(out)
        self.revise = add(
            bar, QLineEdit(placeholderText="继续修改，例如「更简短，保留例子」"), 1
        )
        self.editbtn = btn(bar, "再次优化", lambda: self.start("edit"), "soft")
        self.revise.returnPressed.connect(
            lambda: self.start("edit") if not self.job else None
        )
        bar = line(right)
        self.feedback_btn = btn(bar, "记住偏好", self.feedback)
        self.origin_label = label(bar, "", "muted")
        bar.addStretch()
        self.return_btn = btn(bar, "填回原处", self.putback)
        self.return_btn.setToolTip("先在其他窗口选中文字并按 Ctrl + Alt + Q")
        self.return_btn.setEnabled(False)
        self.src.textChanged.connect(self.update_return_state)
        self.out.textChanged.connect(self.update_return_state)
        self.launch_btn = btn(bar, "复制并打开 AI  ↗", self.launch, "soft")
        self.status = label(right, "", "muted")
        self.status.setWordWrap(True)
        self.orb = Orb(self)
        self.theme(False)
        self.center()
        self.refresh()
        self.showversions({})
        self.install()
        self.keys = Keys(self)
        QApplication.instance().installNativeEventFilter(self.keys)
        self.note("AI 操作会将输入和偏好发给所选服务并使用额度。离线整理仅在本机运行。")
        if len(self.keys.ok) < 2:
            self.note("部分快捷键已被占用，可从托盘或悬浮球打开。")
        if self.broken:
            self.note("本地记录损坏，为保护原文件已暂停保存")
        QShortcut(
            QKeySequence("Ctrl+Return"),
            self,
            activated=lambda: self.start("one") if not self.job else None,
        )
        QShortcut(QKeySequence("Ctrl+N"), self, activated=self.new)
        QShortcut(QKeySequence("Esc"), self, activated=self.hide)

    def note(self, s):
        self.status.setText(s)

    def install(self):
        pm = QPixmap(64, 64)
        pm.fill(Qt.transparent)
        painter = QPainter(pm)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setBrush(QColor("#6554df"))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(0, 0, 64, 64, 18, 18)
        painter.setPen(Qt.white)
        painter.setFont(QFont("Segoe UI Symbol", 28))
        painter.drawText(pm.rect(), Qt.AlignCenter, "✦")
        painter.end()
        self.setWindowIcon(QIcon(pm))
        self.tray = QSystemTrayIcon(self.windowIcon(), self)
        self.menu = QMenu(self)
        self.menu.addAction("打开随手提示", self.open)
        self.menu.addAction("偏好与设置", self.settings)
        self.menu.addAction("退出", QApplication.quit)
        self.tray.setContextMenu(self.menu)
        self.tray.setToolTip("随手提示   Alt + Q")
        self.tray.activated.connect(
            lambda a: self.open()
            if a in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick)
            else None
        )
        self.tray.show()
        self.orb.setVisible(self.opts["ball"])

    def open(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()
        self.src.setFocus()

    def closeEvent(self, event):
        if self.tray.isSystemTrayAvailable():
            event.ignore()
            self.hide()
            if not getattr(self, "tip", False):
                self.tray.showMessage(
                    "随手提示", "已收起到托盘。按 Alt + Q 唤出，右键托盘图标可退出。"
                )
                self.tip = True
        else:
            QApplication.quit()

    def finish(self):
        if self.job:
            self.job.stop.set()
        for i in self.keys.ok:
            U.UnregisterHotKey(None, i)
        self.tray.hide()
        self.orb.hide()

    def capture(self, n=0):
        if QApplication.activeModalWidget():
            return
        if self.job:
            return self.open()
        if any(U.GetAsyncKeyState(k) & 32768 for k in (17, 18, 81)):
            if n < 35:
                QTimer.singleShot(40, lambda: self.capture(n + 1))
            return
        origin = self.foreground()
        if not origin:
            return self.note("请从其他窗口选中文字后再按快捷键")
        self.clear_origin()
        seq = U.GetClipboardSequenceNumber()
        tap(17, 67)

        def take(i=0):
            if U.GetClipboardSequenceNumber() == seq and i < 12:
                QTimer.singleShot(50, lambda: take(i + 1))
                return
            text = (
                QApplication.clipboard().text()
                if U.GetClipboardSequenceNumber() != seq
                else ""
            )
            if self.foreground() != origin:
                self.open()
                return self.note("取词期间窗口已切换，已取消取词。")
            self.open()
            if not text.strip():
                return self.note("未获取选中文字，可手动粘贴。")
            if self.opts["instant"] and self.model_id() != "豆包工作模式":
                self.new()
                self.set_origin(origin, text)
                self.src.setPlainText(text)
                return self.start("one")
            self.set_origin(origin, text)
            self.src.appendPlainText(text)
            self.note("选文已追加到输入框，检查后再生成。")

        QTimer.singleShot(100, take)

    def dictate(self):
        self.src.setFocus()
        self.note("使用 Windows 听写，按 Win + H 可停止。语音由系统处理。")
        QTimer.singleShot(180, lambda: tap(91, 72) if self.src.hasFocus() else None)

    def save(self):
        if self.broken:
            return
        try:
            store.parent.mkdir(exist_ok=True, parents=True)
            if store.exists() and not store.with_suffix(".v2.bak").exists():
                e.shutil.copyfile(store, store.with_suffix(".v2.bak"))
            tmp = store.with_suffix(".tmp")
            tmp.write_text(
                json.dumps(dict(options=self.opts, rows=self.rows), ensure_ascii=False),
                "utf8",
            )
            tmp.replace(store)
        except OSError:
            self.note("无法写入本地记录，请检查磁盘和权限")

    def settings(self):
        self.open()
        d = QDialog(self)
        d.setWindowTitle("偏好与设置")
        d.resize(540, 510)
        b = box(d, p=20, g=10)
        label(b, "个人偏好", "head")
        label(b, "随 AI 请求一起发送。只写长期习惯，当前要求优先。", "muted")
        pref = add(
            b,
            QPlainTextEdit(
                placeholderText="例如：我是零基础大学生，讲公式时先解释符号，再带数字算一遍。"
            ),
        )
        pref.setPlainText(self.opts["pref"])
        checks = {}
        for k, s in [
            ("dark", "深色模式"),
            ("auto", "生成后自动复制当前版本"),
            ("hide", "自动复制成功后收起窗口"),
            ("ball", "显示桌面悬浮球"),
            ("instant", "划词后替换当前草稿并直接发给所选服务优化（使用额度）"),
            ("history", "在本机保存最近 150 条记录，收藏单独保留"),
        ]:
            checks[k] = add(b, QCheckBox(s))
            checks[k].setChecked(self.opts[k])
        checks["auto"].toggled.connect(checks["hide"].setEnabled)
        checks["hide"].setEnabled(self.opts["auto"])
        label(b, "历史、收藏和偏好为本机明文。关闭历史不删除已有记录。", "muted")
        label(b, "划词会使用剪贴板。Windows 听写受系统语言和麦克风权限影响。", "muted")
        r = line(b)
        btn(r, "清空非收藏历史", self.clear_history)
        r.addStretch()
        btn(r, "取消", d.reject)
        btn(r, "保存设置", d.accept, "go")
        if d.exec():
            self.opts.update({k: v.isChecked() for k, v in checks.items()})
            self.opts["pref"] = pref.toPlainText().strip()
            self.theme(False)

            self.orb.setVisible(self.opts["ball"])
            self.save()

    def clear_history(self):
        if (
            QMessageBox.question(self, "清空历史", "确定删除所有未收藏的历史记录？")
            == QMessageBox.Yes
        ):
            self.rows = [r for r in self.rows if r["star"]]
            if self.current not in self.rows:
                self.current = None
            self.refresh()
            self.save()

    def theme(self, toggle=True):
        if toggle:
            self.opts["dark"] = not self.opts["dark"]
            self.save()
        bg, side, paper, fg, muted, edge, soft, accent, hover = (
            (
                "#161722",
                "#1e2030",
                "#242638",
                "#f0effc",
                "#b1b4cd",
                "#37394c",
                "#37335c",
                "#c1b6ff",
                "#41435b",
            )
            if self.opts["dark"]
            else (
                "#f5f6fb",
                "#eceef7",
                "#ffffff",
                "#20223b",
                "#60657f",
                "#dfe2ee",
                "#ebe8ff",
                "#5940cb",
                "#e0dcff",
            )
        )
        self.setStyleSheet(f"""
        QWidget {{background:{bg};color:{fg};font:14px 'Microsoft YaHei UI';}}
        QLabel,QCheckBox,QTabBar {{background:transparent;}}
        QLabel#title {{font-size:22px;font-weight:bold;}}
        QLabel#brand {{font-size:21px;color:{accent};font-weight:bold;padding:6px;}}
        QLabel#head {{font-size:16px;font-weight:bold;}}
        QLabel#badge {{background:{soft};color:{accent};padding:4px 9px;border-radius:9px;font-weight:bold;}}
        QLabel#muted {{font-size:12px;color:{muted};}}
        QFrame#side,QListWidget {{background:{side};border:none;}}
        QFrame#paper {{background:{paper};border:1px solid {edge};border-radius:16px;}}
        QPlainTextEdit {{font-size:16px;background:{paper};border:1px solid {paper};border-radius:8px;padding:5px;selection-background-color:#7056da;selection-color:white;}}
        QPlainTextEdit:focus {{border-color:{edge};}}
        QLineEdit,QComboBox {{padding:7px 9px;background:{paper};border:1px solid {edge};border-radius:8px;}}
        QComboBox::drop-down {{border:none;width:18px;}}
        QComboBox::down-arrow {{image:url("{pathlib.Path(__file__).with_name("arrow.svg").as_posix()}");width:12px;height:9px;}}
        QPushButton {{padding:8px 12px;background:{paper};border:1px solid {edge};border-radius:9px;}}
        QPushButton#sub {{background:transparent;color:{muted};border-color:transparent;}}
        QPushButton#soft,QTabBar::tab:selected {{background:{soft};color:{accent};border-color:transparent;}}
        QPushButton:hover,QPushButton#soft:hover,QPushButton#sub:hover,QListWidget::item:selected {{background:{hover};color:{fg};}}
        QPushButton#go {{background:#6150d7;color:white;border:1px solid #6150d7;font-weight:bold;padding:9px 18px;}}
        QPushButton#go:hover {{background:#503fc3;}}
        QPushButton:disabled {{color:{muted};}}
        QListWidget::item {{padding:9px 5px;border-radius:8px;}}
        QTabBar::tab {{padding:6px 10px;color:{muted};border-radius:7px;}}
        QMenu::item {{padding:8px 18px;}} QMenu::item:selected {{background:{soft};}}
        """)

    def refresh(self):
        self.items.clear()
        key = self.find.text().lower()
        for row in self.rows:
            if row.get("project", "默认项目") != self.active:
                continue
            if self.filter.currentIndex() and not row["star"]:
                continue
            if key not in (row["src"] + " ".join(row["versions"].values())).lower():
                continue
            title = " ".join(row["src"].split()) or "手动编辑"
            item = QListWidgetItem(
                ("★ " if row["star"] else "")
                + title[:10]
                + ("…" if len(title) > 10 else "")
                + "\n"
                + row["time"]
                + " · "
                + row["target"]
            )
            item.setToolTip(title[:150])
            item.setData(Qt.UserRole, row["id"])
            self.items.addItem(item)
            if row is self.current:
                self.items.setCurrentItem(item)
        self.star.setText(
            "★ 已收藏" if self.current and self.current["star"] else "☆ 收藏"
        )

    def selected(self):
        it = self.items.currentItem()
        if it:
            return next((r for r in self.rows if r["id"] == it.data(Qt.UserRole)), None)

    def load(self, item):
        if self.job:
            return
        r = self.selected()
        if not r:
            return
        self.reset_context()
        self.current = r
        self.src.setPlainText(r["src"])
        self.target.setCurrentText(r["target"])
        self.kind.setCurrentText(r["kind"])
        self.stylebox.setCurrentText(r["style"])
        self.showversions(r["versions"], r.get("active"))
        self.revise.clear()
        self.star.setText("★ 已收藏" if r["star"] else "☆ 收藏")
        self.note("已打开记录。再次优化会生成新的记录。")

    def remove(self):
        r = self.selected()
        if (
            r
            and QMessageBox.question(
                self, "删除记录", "确定从本机删除这条记录和其中的所有版本？"
            )
            == QMessageBox.Yes
        ):
            self.rows.remove(r)
            if self.current is r:
                self.current = None
            self.refresh()
            self.save()

    def sync(self):
        if self.index:
            self.versions[self.index] = self.out.toPlainText()

    def record(self, star=False):
        self.sync()
        self.current = dict(
            project=self.active,
            model=self.model.currentText(),
            id=uuid.uuid4().hex,
            src=self.src.toPlainText(),
            versions=self.versions.copy(),
            star=star,
            target=self.target.currentText(),
            style=self.stylebox.currentText(),
            kind=self.kind.currentText(),
            time=datetime.datetime.now().strftime("%m/%d %H:%M"),
            active=self.index,
        )
        if star or self.opts["history"]:
            self.rows.insert(0, self.current)
            excess = [r for r in self.rows if not r["star"]][150:]
            self.rows = [r for r in self.rows if r not in excess]
            self.save()
        self.refresh()

    def favorite(self):
        if not self.out.toPlainText().strip():
            return self.note("请先生成或填写提示词")
        if not self.index:
            self.showversions({"自定义": self.out.toPlainText()})
        self.sync()
        if (
            not self.current
            or self.current["src"] != self.src.toPlainText()
            or self.current["versions"] != self.versions
        ):
            self.record(True)
        else:
            self.current["star"] = not self.current["star"]
            if self.current not in self.rows:
                self.rows.insert(0, self.current)
            elif not self.opts["history"] and not self.current["star"]:
                self.rows.remove(self.current)
            self.refresh()
            self.save()
        self.note("已收藏当前内容" if self.current["star"] else "已取消收藏")

    def showversions(self, versions, active=None):
        self.versions = versions.copy()
        self.tabs.blockSignals(True)
        while self.tabs.count():
            self.tabs.removeTab(0)
        for name in versions:
            self.tabs.addTab(name)
        self.index = active if active in versions else next(iter(versions), "")
        if self.index:
            self.tabs.setCurrentIndex(list(versions).index(self.index))
        self.tabs.setVisible(len(versions) > 1)
        self.tabs.blockSignals(False)
        self.out.setPlainText(versions.get(self.index, ""))

    def switch(self, i):
        if i < 0 or self.job:
            return
        self.sync()
        self.index = self.tabs.tabText(i)
        self.out.setPlainText(self.versions[self.index])
        if self.index in e.styles:
            self.stylebox.setCurrentText(self.index)

    def example(self):
        if self.src.toPlainText():
            return self.note("请新建后再试示例")
        self.src.setPlainText(
            "想做一个个人网站，简洁高级，有点动画但别太花，手机上也得好看。"
        )

    def new(self):
        if self.job:
            return self.note("请等待生成完成或先停止")
        self.reset_context()
        self.current = None
        self.src.clear()
        self.revise.clear()
        self.showversions({})
        self.items.clearSelection()
        self.items.setCurrentRow(-1)
        self.star.setText("☆ 收藏")
        self.src.setFocus()
        self.note("写下你的想法，Ctrl + Enter 直接生成")

    def copy(self):
        text = self.out.toPlainText().strip()
        if not text:
            return self.note("暂无可复制内容")
        clip = QApplication.clipboard()
        clip.setText(text)
        if clip.text() != text:
            return self.note("剪贴板忙，请重试")
        self.note("已复制当前版本")
        return True

    def commit(self, versions, active=None):
        self.showversions(versions, active)
        if self.origin:
            self.origin_source = self.src.toPlainText()
        self.update_return_state()
        self.record()
        self.revise.clear()
        self.note("已生成，可继续修改或收藏")
        if self.opts["auto"] and self.copy() and self.opts["hide"]:
            self.hide()

    def offline(self):
        s = self.src.toPlainText().strip()
        if not s:
            return self.note("请先填写需求")
        text = e.offline(
            s, self.kind.currentText(), self.stylebox.currentText() == "详细"
        )
        if self.stylebox.currentText() == "专业":
            text += "\n" + e.styles["专业"]
        if self.target.currentIndex():
            text += "\n" + e.targets[self.target.currentText()]
        if self.opts["pref"]:
            text += "\n个人偏好（适用时参考）\n" + self.opts["pref"]
        if self.background():
            text += "\n" + self.background()
        self.commit({"离线": text})

    def lock(self, on):
        for w in (
            self.api_btn,
            self.model,
            self.project_select,
            self.manage,
            self.context_btn,
            self.template_btn,
            self.feedback_btn,
            self.launch_btn,
            self.compare_btn,
            self.local,
            self.check,
            self.multi,
            self.editbtn,
            self.sample,
            self.voice,
            self.tabs,
            self.copybtn,
            self.star,
            self.kind,
            self.target,
            self.stylebox,
            self.items,
            self.revise,
        ):
            w.setEnabled(not on)
        self.return_btn.setEnabled(False) if on else self.update_return_state()
        self.src.setReadOnly(on)
        self.out.setReadOnly(on)
        self.go.setText("停止生成" if on else "直接生成   Ctrl + Enter")

    def start(self, mode):
        if self.job:
            self.job.stop.set()
            self.job = None
            self.lock(False)
            self.out.setPlainText(self.previous)
            return self.note("已停止，保留原结果")
        s = self.src.toPlainText().strip()
        if not s:
            return self.note("请先输入需求")
        self.previous = self.out.toPlainText()
        data = dict(
            mode=mode,
            原话=s,
            个人偏好=self.opts["pref"],
            场景=self.kind.currentText(),
            场景建议=e.rules[self.kind.currentText()],
            目标平台=self.target.currentText(),
            写法=e.targets[self.target.currentText()],
            style=self.stylebox.currentText(),
        )
        data.update(_model=self.model_id(), 参考背景=self.background())
        if mode == "edit":
            if self.origin and self.origin_source != self.src.toPlainText():
                return self.note("选文已更新，请先重新生成提示词")
            if not self.previous.strip() or not self.revise.text().strip():
                return self.note("需要已有结果和修改意见")
            data.update(现有提示词=self.previous, 修改意见=self.revise.text())
        self.lock(True)
        self.note(
            "正在检查需求完整性…"
            if mode == "check"
            else "正在连接所选服务，生成中可随时停止…"
        )
        self.job = Job(data)
        self.job.status.connect(self.job_status, Qt.QueuedConnection)
        self.job.progress.connect(self.progress, Qt.QueuedConnection)
        self.job.result.connect(self.result, Qt.QueuedConnection)
        threading.Thread(target=self.job.run, daemon=True).start()

    @Slot(str)
    def job_status(self, s):
        if self.job and self.sender() == self.job:
            self.note(s)

    @Slot(str)
    def progress(self, text):
        if (
            not self.job
            or self.sender() != self.job
            or self.job.data["mode"] == "check"
        ):
            return
        self.out.setPlainText(text.replace(e.separator, "\n──────────\n"))
        self.out.moveCursor(QTextCursor.End)
        self.note("正在生成  ·  " + str(len(text)) + " 字")

    @Slot(str, str)
    def result(self, text, error):
        if not self.job or self.sender() != self.job:
            return
        if self.job.data.get("_model") == "豆包工作模式":
            self.open()
        mode = self.job.data["mode"]
        self.job = None
        self.lock(False)
        if error or not text:
            self.out.setPlainText(self.previous)
            return self.note(error or "没有收到结果，请重试")
        if mode == "check":
            try:
                doc = json.loads(text[text.index("{") : text.rindex("}") + 1])
                self.questions(doc)
            except (ValueError, TypeError, KeyError, AttributeError):
                self.note("追问格式异常，请重试或直接生成")
            return
        style = self.stylebox.currentText()
        if mode == "multi":
            parts = [v.strip() for v in text.split(e.separator)]
            if len(parts) == 3 and all(parts):
                self.commit(dict(zip(e.styles, parts)), style)
            else:
                self.commit({"合并": text})
                self.note("没有识别到三个版本，已保留全部原文")
        else:
            self.commit({style: text})

    def questions(self, doc):
        d = QDialog(self)
        d.setWindowTitle("需求检查")
        d.resize(675, min(730, self.screen().availableGeometry().height() - 64))
        b = box(d, p=18, g=12)
        label(b, "补充几个细节" if doc["questions"] else "需求已清楚", "title")
        desc = label(b, "")
        desc.setTextFormat(Qt.PlainText)
        desc.setWordWrap(True)
        desc.setText(doc["summary"])
        self.review_panel(b, doc)
        answers = []
        body = scrolling(b)
        for q in doc["questions"][:3]:
            title = label(body, "", "head")
            title.setTextFormat(Qt.PlainText)
            title.setWordWrap(True)
            title.setText(q["q"])
            c = combo(body, [""] + q["choices"][:4])
            c.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            c.setEditable(True)
            c.lineEdit().setPlaceholderText("选择、自己填写或留空跳过")
            answers.append((q["q"], c))
        body.addStretch()
        r = line(b)
        btn(r, "返回编辑", d.reject)
        r.addStretch()
        btn(r, "跳过并直接生成", lambda: d.done(2))
        btn(r, "确认并生成", d.accept, "go")
        action = d.exec()
        if action == 1:
            detail = "\n".join(
                q + " " + c.currentText().strip()
                for q, c in answers
                if c.currentText().strip()
            )
            if detail:
                self.src.appendPlainText(detail)
        if action:
            self.start("one")
        else:
            self.note("已返回编辑，可以继续补充需求")


def main():
    app = QApplication(sys.argv)
    translator = ChineseMenu(app)
    app.installEventFilter(translator)
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    if "--self-test" in sys.argv:
        import tempfile
        import ssl

        ssl.create_default_context()
        import doubao_desktop

        if not doubao_desktop.client():
            sys.exit(2)

        global store
        with tempfile.TemporaryDirectory() as folder:
            store = pathlib.Path(folder) / "test.json"
            w = Studio()
            w.show()
            app.processEvents()
            w.example()
            w.offline()
            ok = bool(w.out.toPlainText() and store.exists())
            for service in ["DeepSeek API", "豆包 API"]:
                w.model.setCurrentText(service)
                ok = ok and w.model_id()[0] == service
            w.finish()
            sys.exit(0 if ok else 1)
    if "--demo" in sys.argv:
        import tempfile

        with tempfile.TemporaryDirectory() as folder:
            store = pathlib.Path(folder) / "demo.json"
            w = Studio()
            w.setWindowTitle("随手提示 3.2 · 临时演示")
            w.model.setCurrentText("豆包工作模式")
            w.src.setPlainText(
                "请把这句话改成一条清晰简短的提示词：周末想带爸妈去杭州玩两天，从上海坐高铁出发，想看西湖，走半小时需要休息。"
            )
            app.aboutToQuit.connect(w.finish)
            w.open()
            app.exec()
            return
    name = "SuishouPrompt_v2_" + os.environ.get("USERNAME", "local")
    sock = QLocalSocket()
    sock.connectToServer(name)
    if sock.waitForConnected(400):
        sock.write(b"open")
        sock.waitForBytesWritten(300)
        return
    server = QLocalServer()
    server.setSocketOptions(QLocalServer.UserAccessOption)
    server.listen(name)
    w = Studio()

    def incoming():
        c = server.nextPendingConnection()
        if c:
            c.deleteLater()
        w.open()

    server.newConnection.connect(incoming)
    app.aboutToQuit.connect(w.finish)
    w.open()
    app.exec()
