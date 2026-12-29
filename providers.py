"""Fixed endpoints. Never put an API key in project settings or model prompts."""

import json, os, urllib.error, urllib.request
import win32cred, pywintypes

services = {
    "DeepSeek API": (
        "https://api.deepseek.com/chat/completions",
        "deepseek-flash",
        "DEEPSEEK_API_KEY",
        "https://platform.deepseek.com/api_keys",
    ),
    "豆包 API": (
        "https://ark.cn-beijing.volces.com/api/v3/chat/completions",
        "doubao-seed-2-2-turbo-261215",
        "ARK_API_KEY",
        "https://ark.volcengine.com/region:cn-beijing/apikey",
    ),
}


class ProviderError(Exception):
    pass


def credential(name, action="read", value=""):
    target = "SuishouPrompt/" + services[name][2]
    try:
        if action == "write":
            win32cred.CredWrite(
                dict(
                    Type=win32cred.CRED_TYPE_GENERIC,
                    TargetName=target,
                    UserName="SuishouPrompt",
                    CredentialBlob=value,
                    Persist=win32cred.CRED_PERSIST_LOCAL_MACHINE,
                ),
                0,
            )
        elif action == "delete":
            win32cred.CredDelete(target, win32cred.CRED_TYPE_GENERIC, 0)
        else:
            return win32cred.CredRead(target, win32cred.CRED_TYPE_GENERIC, 0)[
                "CredentialBlob"
            ].decode("utf-16-le")
    except pywintypes.error as exc:
        if exc.winerror == 1168 and action != "write":
            return ""
        raise ProviderError("无法访问 Windows 凭据管理器，请检查权限。") from None


def key(name):
    return os.getenv(services[name][2], "").strip() or credential(name)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ProviderError("接口发生重定向，已停止请求。")


def complete(name, model, system, prompt, stop, emit):
    token = key(name)
    if not token:
        raise ProviderError("请点击顶部「API 设置」，填写 " + name + " 密钥。")
    payload = dict(
        model=model,
        stream=True,
        messages=[
            dict(role="system", content=system),
            dict(role="user", content=prompt),
        ],
    )
    req = urllib.request.Request(
        services[name][0],
        data=json.dumps(payload, ensure_ascii=False).encode(),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + token,
            "Accept": "text/event-stream",
        },
    )
    text = ""
    done = False
    try:
        if stop.is_set():
            return
        with urllib.request.build_opener(NoRedirect).open(req, timeout=100) as response:
            for raw in response:
                if stop.is_set():
                    return
                line = raw.decode("utf8").strip()
                if not line.startswith("data:"):
                    continue
                body = line[5:].strip()
                if body == "[DONE]":
                    done = True
                    break
                obj = json.loads(body)
                if obj.get("error"):
                    raise ProviderError(name + " 返回错误，请检查模型、权限与额度。")
                if not obj.get("choices"):
                    continue
                choice = obj["choices"][0]
                if choice.get("finish_reason") in ("length", "content_filter"):
                    raise ProviderError("回答被截断，请缩短需求或换一个模型。")
                delta = choice.get("delta", {}).get("content")
                if delta:
                    text += delta
                    emit(text)
                if choice.get("finish_reason") == "stop":
                    done = True
    except urllib.error.HTTPError as exc:
        reason = {
            400: "请检查模型 ID 和请求内容",
            401: "密钥无效",
            402: "余额不足",
            403: "无模型权限，请检查服务开通状态",
            404: "模型或接入点不存在",
            429: "请求过快或额度不足",
        }.get(exc.code, "服务请求失败")
        raise ProviderError(f"{name} · {exc.code} · {reason}") from None
    except (OSError, ValueError, TypeError) as exc:
        raise ProviderError(name + " 连接或解析失败，请检查网络和密钥格式。") from None
    if not text.strip() or not done:
        raise ProviderError(name + " 未返回完整结果，请重试。")
    return text.strip()
