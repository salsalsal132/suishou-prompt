import io, json, threading, unittest
from unittest.mock import patch
import engine, providers


class Tests(unittest.TestCase):
    def test_api(self):
        for name, (url, model, _, _) in providers.services.items():
            with (
                self.subTest(name=name),
                patch.object(providers, "key", return_value="test-only"),
                patch("urllib.request.build_opener") as build,
            ):
                body = 'data: {"choices":[{"delta":{"reasoning_content":"hidden"}}]}\n\ndata: {"choices":[{"delta":{"content":"示例"}}]}\n\ndata: [DONE]\n'
                build.return_value.open.return_value = io.BytesIO(body.encode())
                updates = []
                answer = engine.stream(
                    dict(_model=(name, model), mode="one", style="精简", 原话="测试"),
                    threading.Event(),
                    updates.append,
                )
                req = build.return_value.open.call_args.args[0]
                self.assertEqual(req.full_url, url)
                self.assertEqual(json.loads(req.data)["model"], model)
                self.assertNotIn(b"test-only", req.data)
                self.assertEqual(answer, "示例")
                self.assertEqual(updates, ["示例"])

    def test_no_key(self):
        with patch.object(providers, "key", return_value=""):
            with self.assertRaises(providers.ProviderError):
                engine.stream(
                    dict(_model=("豆包 API", "model"), mode="answer", prompt="test"),
                    threading.Event(),
                    print,
                )


if __name__ == "__main__":
    unittest.main()
