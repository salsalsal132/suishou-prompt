# 随手提示 3.1

**不知道怎么跟 AI 说？把你想做的事随手写下来，它会帮你整理成一段能直接复制给 AI 的提示词。**

例如你写「我想学卷积，完全零基础，别跳步骤」，它可以帮你补充成「请用大白话解释卷积，先说明每个符号，再用一个小矩阵举例，逐步写出每次乘法和加法，最后解释结果代表什么」。

## [下载 Windows 64 位版 EXE](https://github.com/salsalsal132/suishou-prompt/releases/latest/download/SuishouPrompt-Windows-x64.exe)

[所有版本和校验值](https://github.com/salsalsal132/suishou-prompt/releases) · 下载后双击即可，无需安装 Python。程序未做数字签名，Windows 可能提示发布者未知。请从本仓库下载并核对发布页的 SHA-256。

1. 输入你想让 AI 做的事。想先试试，点「离线整理」就行，不需要账号。
2. 想让 AI 帮你改写，在顶部选择生成模型，按下表配置自己的服务。
3. 点「直接生成」，或者先点「检查需求与追问」补充细节。检查结果后复制粘贴到聊天框。

| 生成方式 | 准备工作 |
| --- | --- |
| 离线整理 | 使用本机固定模板，不联网、不调用模型。 |
| DeepSeek API | [获取 API Key](https://platform.deepseek.com/api_keys)，点「API 设置」选择 DeepSeek，粘贴密钥并保存。默认用 `deepseek-flash`，可修改。 |
| 豆包 API | 在[火山方舟](https://ark.volcengine.com/region:cn-beijing/apikey)申请 API Key，选择豆包，填写已开通的模型 ID 或接入点 ID 和密钥。 |
| Codex | 在本机安装并登录 Codex，需要可用的 `codex.exe` 和 app-server。优先使用「Codex 默认」。 |

**DeepSeek 和豆包可以独立使用，无需安装 Codex。** 聊天软件的账号不能代替 API Key。联网生成使用自己的额度，可能产生费用。参考 [DeepSeek 接口说明](https://api-docs.deepseek.com/zh-cn/) 和 [火山方舟接口说明](https://docs.volcengine.com/docs/ark/text-generation)。

顶部「生成模型」决定谁来改写。输入区「写给」只调整提示词风格。例如可以让 DeepSeek 帮你写一段给 ChatGPT 的提示词。

![随手提示的工作台示例](workbench.png)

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

## 从源码运行

在 Windows x64、Python 3.13 环境中测试。在项目目录打开 PowerShell 运行以下命令。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe .\随手提示.pyw
```

本地测试可分别运行 `test_providers.py`、`test_guard.py`、`test_v3.py`。默认使用模拟响应和临时记录，跨软件回填兼容性取决于目标应用。给 `test_v3.py` 加 `--real` 会调用 Codex。

打包时在同一环境安装 PyInstaller 并运行 `build.ps1`。生成的程序位于 dist 目录。
