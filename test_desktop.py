"""Offline checks for the desktop protocol. Never control an actual window."""

import threading
import unittest
from unittest.mock import patch
import engine
import doubao_desktop as db


class DesktopTests(unittest.TestCase):
    def test_response(self):
        for space in ("", " "):
            rows = [
                "随手提示任务 ABCDEF。首行是 SSBEGIN 紧接编号 ABCDEF。",
                "SSBEGIN" + space + "ABCDEF",
                "第一步",
                "第二步",
                "SSEND" + space + "ABCDEF",
            ]
            self.assertEqual(db.unpack(rows, "ABCDEF"), "第一步\n第二步")
            self.assertIsNone(db.unpack(rows, "123456"))
            self.assertIsNone(db.unpack(rows[:-1], "ABCDEF"))
            self.assertIsNone(db.unpack(rows + rows, "ABCDEF"))

    def test_requires_work_mode(self):
        self.assertFalse(db.home(["工作", "按需确认"]))
        self.assertFalse(db.home(["豆包工作，让 AI 帮你干活", "工作", "自动执行"]))
        self.assertTrue(db.home(["豆包工作，让 AI 帮你干活", "工作", "按需确认"]))

    def test_provider(self):
        for mode in ("one", "multi", "check", "edit", "learn"):
            with patch.object(db, "run", return_value="ok") as run:
                result = engine.stream(
                    dict(mode=mode, _model=db.NAME, style="精简", 原话="测试"),
                    threading.Event(),
                    print,
                )
                self.assertEqual(result, "ok")
                self.assertIn("测试", run.call_args.args[1])
                self.assertNotIn("_model", run.call_args.args[1])


if __name__ == "__main__":
    unittest.main()
