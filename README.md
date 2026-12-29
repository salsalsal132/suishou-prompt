# 随手提示 · 把大白话变成 AI 提示词

说个大概就行。随手提示会追问影响结果的细节，再把你的回答整理成一段可以直接发给 AI 的话。

**[下载 Windows 版（64 位 EXE）](https://github.com/salsalsal132/suishou-prompt/releases/latest/download/SuishouPrompt-Windows-x64.exe)**　·　[查看所有版本与校验值](https://github.com/salsalsal132/suishou-prompt/releases)

双击运行，无需安装 Python。离线模板免登录，智能追问和改写可选 DeepSeek、豆包或 Codex。

## 比如，周末想带爸妈出去玩

**你只想到一句话**

> 周末想带爸妈去杭州玩两天，别太累，帮我安排一下。

点「检查需求与追问」，把容易漏掉的细节补上。下面是一组示例。

| 随手提示问 | 你来选或填 |
| --- | --- |
| 从哪里出发，怎么去？ | 从上海坐高铁，周六去、周日回 |
| “别太累”具体指什么？ | 爸妈不方便爬坡，走半小时就得歇一歇 |
| 有没有特别想去的地方？ | 想看西湖，其他地方随意 |

**最后，复制这段给 AI**

> 请安排一家三口的杭州两日游。我们周六从上海坐高铁出发，周日返回，最想去西湖。爸妈不方便爬坡，请优先选平坦的路线，每段步行控制在 30 分钟以内，中途安排能坐下休息的地方。
>
> 按上午、下午列出行程，写清楚每段怎么走、大概要走多久。如果爸妈累了，标出可以直接跳过的景点。

已经想好细节了？点「直接生成」就能跳过追问。还可以一次生成精简、专业、详细三版，挑一版继续改。

![随手提示工作台示例：把带爸妈去杭州的想法整理成一段可以复制的提示词](workbench.png)

## 第一次使用

1. 下载上面的 EXE，双击打开。程序未签名，Windows 可能提示发布者未知，请认准本仓库发布页并核对 SHA-256。
2. 在「说说你的需求」里输入一句话。点「离线整理」可以先试固定模板。
3. 想用 AI 追问或改写，按下表选一种服务。生成后点「复制提示词」，粘贴到你常用的 AI 聊天框。

| 生成方式 | 准备工作 |
| --- | --- |
| 离线整理 | 使用本机固定模板，不联网、不调用模型。 |
| DeepSeek API | [获取 API Key](https://platform.deepseek.com/api_keys)，点「API 设置」选择 DeepSeek，粘贴密钥并保存。默认用 `deepseek-flash`，可修改。 |
| 豆包 API | 在[火山方舟](https://ark.volcengine.com/region:cn-beijing/apikey)申请 API Key，选择豆包，填写已开通的模型 ID 或接入点 ID 和密钥。 |
| Codex | 在本机安装并登录 Codex，需要可用的 `codex.exe` 和 app-server。优先使用「Codex 默认」。 |

**DeepSeek 和豆包可以独立使用，无需安装 Codex。** 聊天软件的账号不能代替 API Key。联网生成使用自己的额度，可能产生费用。参考 [DeepSeek 接口说明](https://api-docs.deepseek.com/zh-cn/) 和 [火山方舟接口说明](https://docs.volcengine.com/docs/ark/text-generation)。

顶部「生成模型」决定谁来改写。输入区「写给」只调整提示词风格。例如可以让 DeepSeek 帮你写一段给 ChatGPT 的提示词。

## 常用操作

| 快捷键 | 用途 |
| --- | --- |
| Alt + Q | 显示工作台 |
| Ctrl + Alt + Q | 获取选中的文字 |
| Ctrl + Enter | 生成提示词 |
| Ctrl + N | 新建 |
| Esc | 收起窗口 |

- 选择「生成三个版本」可比较精简、专业和详细稿。「对比回答」会用同一个模型分别回答原话与优化稿，发起两次请求。
- 在模板库用 `{{课程}}` 这样的变量制作表单。按项目保存背景和偏好，临时聊天内容由你手动提供。
- 先在其他软件选中可编辑文字，再按划词快捷键。回填前核对目标，选区或窗口变化时请手动粘贴。避免在终端、密码框等敏感页面使用。
- 关闭窗口通常会收起到托盘。升级前请先从托盘退出旧版。

## 数据和隐私

密钥保存在本机 Windows 凭据管理器，可在「API 设置」移除。也可使用环境变量 `DEEPSEEK_API_KEY` 或 `ARK_API_KEY`，环境变量优先。

历史、收藏、模板和偏好以明文保存在 `%LOCALAPPDATA%\SuishouPrompt`，可能含备份。请勿分享该目录。联网优化会把相关输入、偏好和附加背景发给所选服务。划词和复制使用系统剪贴板，听写由 Windows 处理。

<details>
<summary>开发者选项 · 从源码运行、测试与打包</summary>


在 Windows x64、Python 3.13 环境中测试。在项目目录打开 PowerShell 运行以下命令。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe .\随手提示.pyw
```

本地测试可分别运行 `test_providers.py`、`test_guard.py`、`test_v3.py`。默认使用模拟响应和临时记录，跨软件回填兼容性取决于目标应用。给 `test_v3.py` 加 `--real` 会调用 Codex。

打包时在同一环境安装 PyInstaller 并运行 `build.ps1`。生成的程序位于 dist 目录。

</details>
