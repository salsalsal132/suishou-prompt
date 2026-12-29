from widgets import *
import win32gui, win32process, re

models = "gpt-6.3-astra gpt-6.2-astra gpt-6.2-sol gpt-6.1-terra gpt-6.1-sol gpt-6-astra gpt-6-sol gpt-6-luna gpt-5.6-luna".split()
sites = {
    "ChatGPT": "https://chatgpt.com/",
    "豆包": "https://www.doubao.com/chat/",
    "DeepSeek": "https://chat.deepseek.com/",
    "Codex": "https://chatgpt.com/codex",
    "Claude": "https://claude.ai/new",
    "Gemini": "https://gemini.google.com/app",
}
builtins = {
    "期末复习": "我是{{基础}}，准备参加{{课程}}考试。请用大白话讲解{{知识点}}，先解释符号，再用一道例题逐步代入计算。",
    "实验报告": "请根据我提供的{{实验名称}}实验数据和模板整理实验报告。保留{{格式要求}}，标出缺失数据，不能编造测量结果。",
    "软件开发": "请使用{{技术栈}}实现{{核心功能}}，运行环境为{{系统环境}}。请给出运行方式，并按{{验收条件}}测试。",
    "改写文案": "请把以下文字改写成适合{{读者}}阅读的{{文体}}，语气{{语气}}。保留事实和数字。\n{{原文}}",
}


def dialog(parent, title, width=580, height=420):
    d = QDialog(parent)
    d.setWindowTitle(title)
    d.resize(width, height)
    b = box(d, p=18, g=12)
    label(b, title, "title")
    return d, b


def footer(d, b, title):
    r = line(b)
    r.addStretch()
    btn(r, "取消", d.reject)
    btn(r, title, d.accept, "go")


def textlabel(b, s):
    l = label(b, "")
    l.setTextFormat(Qt.PlainText)
    l.setWordWrap(True)
    l.setText(s)
    return l


def editor(b, placeholder, value=""):
    w = add(b, QPlainTextEdit(placeholderText=placeholder), 1)
    w.setPlainText(value)
    return w


def scrolling(b):
    a = add(b, QScrollArea(), 1)
    a.setWidgetResizable(True)
    a.setFrameShape(QFrame.NoFrame)
    content = QWidget()
    a.setWidget(content)
    return box(content, p=5)


class Workspace:
    def center(self):
        self.move(self.screen().availableGeometry().center() - self.rect().center())

    def init_projects(self):
        self.projects = self.opts.setdefault("projects", {"默认项目": {}})
        self.active = self.opts.get("active", "默认项目")
        self.library = self.opts.setdefault("templates", dict(builtins))
        self.context = ""
        self.origin = None
        self.origin_source = None
        self.returning = False

    def project(self):
        return self.projects[self.active]

    def set_model(self, name):
        if name == "豆包工作模式":
            self.note(
                "将使用剪贴板和已登录的豆包工作页。发送期间请勿切换窗口，勿输入敏感内容。"
            )
        self.opts["model"] = name
        self.save()

    def model_id(self):
        import providers

        name = self.model.currentText()
        if name in providers.services:
            return (
                name,
                self.opts.get("api_models", {}).get(name, providers.services[name][1]),
            )
        return name if self.model.currentIndex() else ""

    def project_bar(self, b):
        r = line(b)
        label(r, "当前项目", "muted")
        r.addStretch()
        self.manage = btn(r, "管理项目", self.projects_dialog, "sub")
        self.project_select = combo(b, self.projects)
        self.project_select.setCurrentText(self.active)
        self.project_select.currentTextChanged.connect(self.switch_project)

    def switch_project(self, name):
        if not name or name == self.active:
            return
        self.active = name
        self.opts["active"] = name
        self.new()
        self.find.clear()
        self.refresh()
        self.stylebox.setCurrentText(self.project().get("default", "精简"))
        self.save()
        self.note("已切换项目，临时上下文已清空")

    def projects_dialog(self):
        d, b = dialog(self, "项目记忆")
        r = line(b)
        label(r, self.active, "head").setTextFormat(Qt.PlainText)
        r.addStretch()

        def create():
            name, ok = QInputDialog.getText(d, "新建项目", "项目名称（最多 24 个字）")
            name = name.strip()
            if not ok:
                return
            if not name or len(name) > 24 or name in self.projects:
                return QMessageBox.warning(
                    d, "无法新建", "名称为空、过长或与现有项目重名。"
                )
            self.projects[name] = {}
            self.project_select.addItem(name)
            self.project_select.setCurrentText(name)
            d.reject()
            self.projects_dialog()

        btn(r, "＋ 新建项目", create, "soft")
        textlabel(
            b,
            "这里的资料和已确认偏好会随本项目的优化请求发给所选服务。切换项目会清空当前编辑区，请先收藏要保留的结果。",
        )
        memory = editor(
            b, "项目背景、常用资料、工作要求…", self.project().get("memory", "")
        )
        label(b, "已确认的项目偏好", "head")
        prefs = editor(b, "可直接编辑或清空", self.project().get("pref", ""))
        r = line(b)
        label(r, "默认版本")
        style = combo(r, e.styles)
        style.setCurrentText(self.project().get("default", "精简"))
        r.addStretch()
        footer(d, b, "保存项目")
        if d.exec():
            self.project().update(
                memory=memory.toPlainText().strip(),
                pref=prefs.toPlainText().strip(),
                default=style.currentText(),
            )
            self.stylebox.setCurrentText(style.currentText())
            self.save()

    def background(self):
        return "\n".join(
            k + "：" + v
            for k, v in [
                ("项目资料", self.project().get("memory")),
                ("项目偏好", self.project().get("pref")),
                ("本次对话背景", self.context),
            ]
            if v
        )

    def reset_context(self):
        self.context = ""
        self.context_btn.setText("＋ 上下文")
        self.clear_origin()

    def context_dialog(self):
        d, b = dialog(self, "本次对话的上下文", 670, 510)
        textlabel(
            b,
            "粘贴上一轮对话或导入本项目记录，可先删去隐私内容。仅在本次编辑中随优化请求发送。",
        )
        rows = [r for r in self.rows if r.get("project", "默认项目") == self.active]
        r = line(b)
        choice = combo(
            r,
            ["选择本项目记录"]
            + [x["time"] + "  " + " ".join(x["src"].split())[:21] for x in rows],
        )
        field = editor(b, "上一轮你问了什么？AI 怎么回答的？", self.context)

        def insert():
            if choice.currentIndex():
                row = rows[choice.currentIndex() - 1]
                field.appendPlainText(
                    "原话："
                    + row["src"]
                    + "\n提示词："
                    + row["versions"].get(
                        row.get("active"), next(iter(row["versions"].values()))
                    )
                )

        btn(r, "追加记录", insert)
        btn(
            r,
            "粘贴剪贴板",
            lambda: field.appendPlainText(QApplication.clipboard().text()),
        )
        btn(r, "清空", field.clear)
        footer(d, b, "应用到本次")
        if d.exec():
            self.context = field.toPlainText().strip()
            self.context_btn.setText(
                "背景 · " + str(len(self.context)) + " 字"
                if self.context
                else "＋ 上下文"
            )

    def templates(self):
        d, b = dialog(self, "模板库", 665, 550)
        r = line(b)
        names = combo(r, ["新建模板"] + list(self.library))
        name = add(b, QLineEdit(placeholderText="模板名称"))
        textlabel(
            b,
            "用 {{变量名}} 标出需要填写的地方。相同变量只需填写一次。模板在本机各项目间共享。",
        )
        content = editor(b, "例如：请向{{读者}}介绍{{主题}}，篇幅控制在{{字数}}字。")

        def pick(i):
            k = names.currentText() if i else ""
            name.setText(k)
            content.setPlainText(self.library.get(k, ""))

        names.currentIndexChanged.connect(pick)
        if self.library:
            names.setCurrentIndex(1)

        def save():
            k = name.text().strip()
            if not k or not content.toPlainText().strip():
                return QMessageBox.warning(d, "缺少内容", "请填写模板名和正文")
            if (
                k in self.library
                and QMessageBox.question(d, "更新模板", "替换同名模板？")
                != QMessageBox.Yes
            ):
                return
            self.library[k] = content.toPlainText()
            self.save()
            if names.findText(k) < 0:
                names.addItem(k)
            names.setCurrentText(k)

        def delete():
            if (
                names.currentIndex()
                and QMessageBox.question(d, "删除模板", "删除选中的模板？")
                == QMessageBox.Yes
            ):
                del self.library[names.currentText()]
                names.removeItem(names.currentIndex())
                pick(names.currentIndex())
                self.save()

        btn(r, "删除", delete, "sub")
        btn(r, "保存模板", save, "soft")
        btn(r, "用当前原话", lambda: content.setPlainText(self.src.toPlainText()))

        def fill():
            raw = content.toPlainText()
            if not raw.strip():
                return
            pattern = r"\{\{([^{}\n]+)\}\}"
            keys = list(dict.fromkeys(re.findall(pattern, raw)))
            if keys:
                f, body = dialog(d, "填写模板", 575, 530)
                scroll = scrolling(body)
                fields = {}
                for k in keys:
                    textlabel(scroll, k)
                    fields[k] = editor(scroll, "请填写")
                    fields[k].setFixedHeight(74)
                footer(f, body, "插入到原话")
                if not f.exec():
                    return
                raw = re.sub(
                    pattern, lambda m: fields[m[1]].toPlainText().strip() or m[0], raw
                )
            self.src.appendPlainText(raw)
            d.accept()

        r = line(b)
        r.addStretch()
        btn(r, "关闭", d.reject)
        btn(r, "填写并追加到原话", fill, "go")
        d.exec()

    def review_panel(self, b, doc):
        r = line(b)
        for k, title in [("confirmed", "✓  已明确"), ("missing", "？  待补充")]:
            c = card(r, 1)
            label(c, title, "badge")
            lines = doc.get(k, [])
            if not isinstance(lines, list):
                lines = []
            t = editor(c, "暂无", "\n".join("• " + str(x) for x in lines))
            t.setReadOnly(True)
            t.setFixedHeight(90)

    def feedback(self):
        if not self.out.toPlainText().strip():
            return self.note("生成结果后，选择喜欢的版本再记录偏好")
        d, b = dialog(self, "记录这次反馈", 525, 300)
        textlabel(
            b,
            "仅在当前项目保存版本选择和你填写的反馈。点击左下角「学习偏好」整理建议，再确认是否应用。",
        )
        style = combo(b, e.styles)
        style.setCurrentText(self.stylebox.currentText())
        reason = editor(
            b, "例如：我喜欢这种逐步代入的讲法，公式不要跳步。", self.revise.text()
        )
        footer(d, b, "记录反馈")
        if d.exec():
            items = self.project().setdefault("feedback", [])
            items.append([style.currentText(), reason.toPlainText().strip()])
            self.project()["feedback"] = items[-30:]
            self.save()
            self.note("反馈已记录，可到「学习偏好」查看和确认")

    def learn(self):
        if self.job:
            return
        d, b = dialog(self, "学习偏好 · " + self.active, 640, 580)
        votes = self.project().get("feedback", [])
        counts = {k: sum(1 for item in votes if item[0] == k) for k in e.styles}
        label(b, "   ".join(f"{k}   {v} 票" for k, v in counts.items()), "badge")
        history = editor(
            b,
            "还没有反馈。生成后点击「记住偏好」即可记录。",
            "\n".join(k + "  " + s for k, s in votes[::-1]),
        )
        history.setReadOnly(True)
        textlabel(
            b,
            "只将上方最近 30 条反馈发给所选模型。可直接编辑下方建议，确认后才会写入项目。",
        )
        draft = editor(b, "可填写偏好，或用 AI 提炼建议")
        r = line(b)
        label(r, "建议默认版本")
        style = combo(r, e.styles)
        style.setCurrentText(
            max(counts, key=counts.get)
            if votes
            else self.project().get("default", "精简")
        )
        jobs = []

        def clear():
            if (
                QMessageBox.question(
                    d,
                    "清除反馈",
                    "清除该项目的反馈记录？已确认的项目偏好仍可在管理项目中编辑。",
                )
                == QMessageBox.Yes
            ):
                self.project()["feedback"] = []
                self.save()
                d.reject()

        def suggest():
            if not votes:
                return
            job = Job(dict(mode="learn", feedback=votes, _model=self.model_id()))
            jobs.append(job)
            job.result.connect(finish, Qt.QueuedConnection)
            ai.setEnabled(False)
            ai.setText("提炼中…")
            threading.Thread(target=job.run, daemon=True).start()

        def finish(t, error):
            if not d.isVisible():
                return
            ai.setEnabled(True)
            ai.setText("提炼建议")
            if error:
                QMessageBox.warning(d, "提炼失败", error)
            else:
                draft.setPlainText(t)

        btn(r, "清除反馈", clear, "sub")
        ai = btn(r, "提炼建议", suggest, "soft")
        ai.setEnabled(bool(votes))
        footer(d, b, "确认并追加到项目")
        ok = d.exec()
        for job in jobs:
            job.stop.set()
        if ok:
            pref = (self.project().get("pref", "") + "\n" + draft.toPlainText()).strip()
            self.project().update(pref=pref, default=style.currentText())
            self.stylebox.setCurrentText(style.currentText())
            self.save()

    def compare(self):
        if self.model_id() == "豆包工作模式":
            return self.note(
                "豆包桌面一次只处理一个工作任务，双路对比请选用 API 或 Codex。"
            )
        a = self.src.toPlainText().strip()
        z = self.out.toPlainText().strip()
        if not a or not z:
            return self.note("先填写原话并生成提示词")
        d, b = dialog(self, "实际回答对比", 975, 665)
        textlabel(
            b,
            "用 "
            + self.model.currentText()
            + " 分别回答下方两段提示词，共两次请求。仅生成文字，不执行操作。两边都不额外附加项目资料。",
        )
        r = line(b)
        fields = []
        jobs = []
        labels = []
        for title, source in [("A   原始需求", a), ("B   当前优化稿", z)]:
            c = card(r, 1)
            label(c, title, "head")
            inp = editor(c, "", source)
            inp.setReadOnly(True)
            inp.setMaximumHeight(115)
            labels.append(label(c, "等待开始", "muted"))
            view = editor(c, "回答将在这里显示")
            view.setReadOnly(True)
            fields.append(view)
        row = line(b)
        label(row, "可检查是否漏掉要求、添加了虚构信息或跳过步骤。", "muted")
        row.addStretch()

        def update(i, t):
            if d.isVisible():
                fields[i].setPlainText(t)
                fields[i].moveCursor(QTextCursor.End)

        def finish(i, t, error):
            if not d.isVisible():
                return
            fields[i].setPlainText(t or error)
            labels[i].setText("未完成" if error else f"已完成  ·  {len(t)} 字")

        def run():
            go.setEnabled(False)
            for i, prompt in enumerate([a, z]):
                labels[i].setText("生成中…")
                job = Job(dict(mode="answer", prompt=prompt, _model=self.model_id()))
                jobs.append(job)
                job.progress.connect(lambda t, i=i: update(i, t), Qt.QueuedConnection)
                job.result.connect(
                    lambda t, err, i=i: finish(i, t, err), Qt.QueuedConnection
                )
                threading.Thread(target=job.run, daemon=True).start()

        btn(row, "关闭并停止", d.reject)
        go = btn(row, "开始对比", run, "go")
        d.exec()
        for j in jobs:
            j.stop.set()

    def launch(self):
        if not self.out.toPlainText().strip():
            return self.note("请先生成或填写提示词")
        menu = QMenu(self)
        for name in sorted(sites, key=lambda n: n != self.target.currentText()):
            menu.addAction(name)
        pick = menu.exec(QCursor.pos())
        if pick and self.copy():
            if QDesktopServices.openUrl(QUrl(sites[pick.text()])):
                self.note("已复制，进入 " + pick.text() + " 后按 Ctrl + V 粘贴")
            else:
                self.note("已复制，未能打开浏览器")

    def foreground(self):
        h = win32gui.GetForegroundWindow()
        if not h:
            return
        tid, pid = win32process.GetWindowThreadProcessId(h)
        if pid == os.getpid():
            return
        return (h, pid, win32gui.GetWindowText(h))

    def clear_origin(self):
        self.origin = None
        self.origin_source = None
        self.origin_label.clear()
        self.update_return_state()

    def return_ready(self):
        return bool(
            self.origin
            and not self.returning
            and not self.job
            and self.origin_source == self.src.toPlainText()
            and self.out.toPlainText().strip()
        )

    def update_return_state(self):
        self.return_btn.setEnabled(self.return_ready())

    def set_origin(self, origin, text):
        self.origin = (origin, text)
        self.origin_source = None
        self.origin_label.setText("来自  " + origin[2][:16])
        self.origin_label.setTextFormat(Qt.PlainText)
        self.update_return_state()

    def putback(self):
        if not self.return_ready():
            return self.note("请从其他窗口划词，再为当前需求生成新结果")
        target, text = self.origin
        h, pid, title = target
        if (
            not win32gui.IsWindow(h)
            or win32process.GetWindowThreadProcessId(h)[1] != pid
            or win32gui.GetWindowText(h) != title
        ):
            return self.note("原窗口已变化，请重新划词或手动复制")
        if (
            QMessageBox.question(
                self,
                "确认回填",
                "将替换「"
                + title[:50]
                + "」里仍选中的原文，仅粘贴，不按发送键。请确认目标是可编辑的普通文本框。\n\n原文  "
                + text[:115],
                QMessageBox.Yes | QMessageBox.Cancel,
                QMessageBox.Cancel,
            )
            != QMessageBox.Yes
        ):
            return
        result = self.out.toPlainText()
        source = self.src.toPlainText()
        self.returning = True
        self.update_return_state()

        def fallback():
            self.returning = False
            self.update_return_state()
            self.open()
            self.note("无法确认窗口或选文一致，已取消回填。请手动复制。")

        try:
            if win32gui.IsIconic(h):
                win32gui.ShowWindow(h, 9)
            win32gui.SetForegroundWindow(h)
        except Exception:
            return fallback()

        def verify():
            if self.foreground() != target or self.origin != (target, text):
                return fallback()
            seq = U.GetClipboardSequenceNumber()
            tap(17, 67)

            def apply():
                if (
                    self.foreground() != target
                    or self.origin != (target, text)
                    or self.src.toPlainText() != source
                    or self.out.toPlainText() != result
                    or seq == U.GetClipboardSequenceNumber()
                    or QApplication.clipboard().text() != text
                ):
                    return fallback()
                QApplication.clipboard().setText(result)
                if (
                    QApplication.clipboard().text() != result
                    or self.foreground() != target
                ):
                    return fallback()
                tap(17, 86)
                self.returning = False
                self.clear_origin()
                self.note("已向原窗口粘贴，请在发送前检查")
                self.hide()

            QTimer.singleShot(250, apply)

        QTimer.singleShot(220, verify)

    def api_settings(self):
        import providers as api

        d, b = dialog(self, "API 设置", 610, 455)
        textlabel(
            b,
            "选择服务并填写自己的 API Key。网页聊天账号不能直接代替密钥，调用可能产生费用。保存后自动切换到该服务。",
        )
        sel = combo(b, api.services)
        if self.model.currentText() in api.services:
            sel.setCurrentText(self.model.currentText())
        label(b, "模型 ID（豆包也可用火山方舟接入点 ID）", "head")
        model = add(b, QLineEdit())
        r = line(b)
        label(r, "API Key", "head")
        r.addStretch()
        btn(
            r,
            "打开官方密钥页面 ↗",
            lambda: QDesktopServices.openUrl(QUrl(api.services[sel.currentText()][3])),
            "soft",
        )
        secret = add(b, QLineEdit())
        secret.setEchoMode(QLineEdit.Password)
        info = textlabel(b, "")
        textlabel(
            b,
            "密钥存入 Windows 凭据管理器，不随项目保存。环境变量优先。切换服务时请重新核对模型 ID。",
        )

        def refresh():
            name = sel.currentText()
            model.setText(
                self.opts.get("api_models", {}).get(name, api.services[name][1])
            )
            secret.clear()
            secret.setPlaceholderText("留空沿用现有密钥")
            try:
                info.setText(
                    "使用环境变量 " + api.services[name][2]
                    if os.getenv(api.services[name][2], "").strip()
                    else ("已在本机保存" if api.key(name) else "尚未配置")
                )
            except api.ProviderError as ex:
                info.setText(str(ex))

        def forget():
            if (
                QMessageBox.question(
                    d, "移除密钥", "仅移除此服务在 Windows 凭据管理器中的密钥？"
                )
                != QMessageBox.Yes
            ):
                return
            try:
                api.credential(sel.currentText(), "delete")
            except api.ProviderError as ex:
                return info.setText(str(ex))
            refresh()

        def apply():
            name = sel.currentText()
            value = secret.text().strip()
            mid = model.text().strip()
            if not re.fullmatch(r"[a-zA-Z0-9._-]{1,120}", mid) or mid.startswith("sk-"):
                return info.setText("请检查模型 ID，密钥应填写在下方。")
            try:
                if value:
                    if (
                        not value.isascii()
                        or any(t.isspace() for t in value)
                        or len(value) > 1000
                    ):
                        return info.setText("请检查密钥格式。")
                    api.credential(name, "write", value)
                if not api.key(name):
                    return info.setText("请先填写密钥。")
            except api.ProviderError as ex:
                return info.setText(str(ex))
            self.opts.setdefault("api_models", {})[name] = mid
            self.model.setCurrentText(name)
            self.save()
            d.accept()

        sel.currentIndexChanged.connect(refresh)
        refresh()
        r = line(b)
        btn(r, "移除本机密钥", forget, "sub")
        r.addStretch()
        btn(r, "取消", d.reject)
        btn(r, "保存并使用", apply, "go")
        d.exec()
