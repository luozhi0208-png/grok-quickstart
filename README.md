# Grok Quickstart

**中文** | [English](#english)

一个面向 builder 的极简 **xAI Grok API** 接入工具包：Python 客户端 + 命令行工具 + 可运行示例。xAI 的接口兼容 OpenAI 的 `/chat/completions` 格式，因此整个项目只依赖 `requests`，没有框架和多余抽象，适合快速验证想法、做 demo 或作为更大项目的起点。

> 非官方项目，与 xAI 无隶属关系。使用 Grok API 时请遵守 [xAI 的服务条款](https://x.ai/legal/terms-of-service)。

## 特性

- 一行命令对话：`python -m grok_quickstart chat "你好"`
- 支持 `--stream` 流式输出、`--model` 切换模型、`--system` 系统提示词
- 缺少 `XAI_API_KEY` 时给出清晰提示，不会发出无效请求
- 单测全部 mock HTTP 响应，**没有 API key、没有网络也能跑通**
- 附带 Python 与 `curl` 示例、MIT License、GitHub Actions CI
- Python 3.9+，唯一运行依赖是 `requests`

## 安装

```bash
git clone https://github.com/luozhi0208-png/grok-quickstart.git
cd grok-quickstart

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 可选：安装命令行入口 `grok-quickstart`
pip install -e .
```

只需要真实调用 API 时才需要密钥：在 [console.x.ai](https://console.x.ai/) 创建后导出环境变量。

```bash
export XAI_API_KEY="xai-..."
```

## 快速开始

```bash
# 普通对话
python -m grok_quickstart chat "用三句话解释什么是 RAG。"

# 流式输出
python -m grok_quickstart chat "写一个 Python 快速排序" --stream

# 指定模型和系统提示词
python -m grok_quickstart chat "你好" --model grok-3 --system "回答保持简洁"

# 查看帮助
python -m grok_quickstart chat --help
```

安装为包之后，也可以直接使用命令行入口：

```bash
grok-quickstart chat "你好" --stream
```

没有设置密钥时，命令会以非零状态退出并提示：

```text
error: XAI_API_KEY is not set. Create a key at https://console.x.ai/ and export it before running:

    export XAI_API_KEY="xai-..."
```

## 在 Python 中使用

```python
from grok_quickstart import GrokClient

client = GrokClient()  # 读取 XAI_API_KEY，默认 https://api.x.ai/v1
print(client.chat("你好，介绍一下你自己。"))

# 流式
for fragment in client.chat("写一首关于代码的四行短诗", stream=True):
    print(fragment, end="", flush=True)
```

需要多轮对话时，直接传消息列表：

```python
client = GrokClient()
reply = client.chat_messages([
    {"role": "system", "content": "你是一个简洁的编程助手。"},
    {"role": "user", "content": "Python 里怎么合并两个字典？"},
])
print(reply)
```

## 示例

```bash
python examples/chat.py "你好"
python examples/stream_chat.py "写一首关于代码的短诗"
bash examples/curl.sh "Hello from curl"
```

`examples/curl.sh` 直接用 `curl` 调用 `https://api.x.ai/v1/chat/completions`，可作为不依赖 Python 的最小参考。

## 配置

| 环境变量 | 说明 | 默认值 |
| --- | --- | --- |
| `XAI_API_KEY` | 必填，xAI API 密钥 | — |
| `XAI_BASE_URL` | API 根地址 | `https://api.x.ai/v1` |
| `GROK_MODEL` | 默认模型 | `grok-4` |

对应的 CLI 参数：`--model`、`--base-url`、`--system`、`--temperature`、`--stream`。

模型名称和可用性会随 xAI 更新，请以 [docs.x.ai](https://docs.x.ai/) 为准；如果默认模型在你的账号下不可用，用 `--model` 指定即可。

## 项目结构

```text
.
├── grok_quickstart/
│   ├── __init__.py      # 包导出与版本号
│   ├── __main__.py      # python -m grok_quickstart
│   ├── client.py        # GrokClient：请求构造、SSE 解析、错误处理
│   └── cli.py           # argparse 命令行
├── examples/
│   ├── chat.py
│   ├── stream_chat.py
│   └── curl.sh
├── tests/
│   ├── test_client.py   # mock HTTP，覆盖请求/流式/错误分支
│   └── test_cli.py
├── .github/workflows/ci.yml
├── pyproject.toml
├── requirements.txt
├── LICENSE
└── README.md
```

## 测试

```bash
python -m unittest discover -v
```

所有测试都 mock 了 `requests.post`，不会访问网络，也不需要设置 `XAI_API_KEY`。CI 在 Python 3.9、3.10、3.11、3.12 上执行语法检查和同一套单测。

## 面向 builder / 二次开发

- **协议兼容**：xAI 的聊天接口与 OpenAI 的 `/chat/completions` 一致。本项目只实现最小可用子集，没有引入 SDK 的额外依赖。
- **方便替换**：客户端集中在 `grok_quickstart/client.py`，请求头、超时、错误格式、SSE 解析都在一个文件里，易于改造。
- **可以继续加的东西**：多轮历史管理、重试与退避、结构化输出、工具调用、日志与用量统计。`chat_messages` 已经是多轮消息的入口。
- **更适合做原型**：这是一个 v0.1.0 的快速接入示例，没有做生产级的并发、重试和密钥管理，请按需自行加固。
- **安全**：密钥只从环境变量读取；不要把密钥写进代码、提交记录或示例文件。仓库的 `.gitignore` 已忽略 `.env`。

如果你更习惯 OpenAI 官方 SDK，也可以只把 `base_url` 指向 xAI（需自行安装 `openai`，本项目本身不依赖它）：

```python
from openai import OpenAI

client = OpenAI(
    api_key="xai-...",
    base_url="https://api.x.ai/v1",
)
```

---

## English

A minimal, builder-friendly toolkit for the **xAI Grok API**: a small Python client, a CLI, and runnable examples. xAI exposes an OpenAI-compatible `/chat/completions` endpoint, so the whole project only depends on `requests` — no framework, no generated SDK, easy to read and fork.

> Unofficial project, not affiliated with xAI. Grok API usage is subject to xAI's terms.

### Features

- One-line chat: `python -m grok_quickstart chat "Hello"`
- Streaming via `--stream`, model selection via `--model`, system prompt via `--system`
- Clear error when `XAI_API_KEY` is missing
- Offline unit tests with mocked HTTP (no API key or network required)
- Python and `curl` examples, MIT license, GitHub Actions CI
- Python 3.9+, single runtime dependency: `requests`

### Install

```bash
git clone https://github.com/luozhi0208-png/grok-quickstart.git
cd grok-quickstart
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -e .                 # optional: installs the `grok-quickstart` command
export XAI_API_KEY="xai-..."     # create a key at https://console.x.ai/
```

### Usage

```bash
python -m grok_quickstart chat "Explain RAG in three sentences."
python -m grok_quickstart chat "Write a Python quicksort" --stream
python -m grok_quickstart chat "Hello" --model grok-3 --system "Be concise."
```

Python:

```python
from grok_quickstart import GrokClient

client = GrokClient()  # reads XAI_API_KEY, defaults to https://api.x.ai/v1
print(client.chat("Hello!"))

for fragment in client.chat("Write a four-line poem about code", stream=True):
    print(fragment, end="", flush=True)
```

Configuration: `XAI_API_KEY` (required for real calls), `XAI_BASE_URL` (default `https://api.x.ai/v1`), `GROK_MODEL` (default `grok-4`). Check [docs.x.ai](https://docs.x.ai/) for the current model list.

### Test

```bash
python -m unittest discover -v
```

Tests mock all HTTP calls and run without network access or an API key.

### License

[MIT](LICENSE)
