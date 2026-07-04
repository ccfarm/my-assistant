# Personal Assistant

基于 LangGraph 的单机个人助理：DeepSeek 流式对话 + 多工具 + Skills（可安装的技能） + Soul（用户偏好持久指令）。

![Chat / Skills / Soul 三个主要页面](./docs/screenshots/image.png)

## 特性

- **多会话**：新建 / 切换 / 删除，历史存 SQLite（LangGraph checkpointer）
- **DeepSeek 流式对话**：SSE 边输出边渲染，工具调用/结果单独展示
- **工具集**（LLM 自主决定调用）：
  - `web_search` — Tavily 网页搜索
  - `fetch_url_as_text` — 抓取单个 URL 正文
  - `http_request` — 通用 HTTP（curl 风格），可调公开 API
  - `bash` — 本机 shell（默认只读操作）
  - `get_current_time` — 当前日期/时间（可传 IANA 时区）
  - `calc` — 安全表达式计算器（AST 白名单）
  - `install_skill_from_url` — 从 GitHub / raw URL 安装 Skill
- **Skills 系统**：Claude Skills 风格的 `SKILL.md`（frontmatter + 指令）。支持从 GitHub 目录整个下载（含 scripts / references / assets）、启停、本地目录扫描（`data/skills/*` 拖入即用），启用的 skill 会在每轮 LLM 调用前注入到 SystemPrompt
- **Soul**：单文件 `data/soul.md`，用来写"你希望助手如何回应"的持久指令，每轮自动前置到 SystemPrompt
- **单机部署**：后端默认 `127.0.0.1:8000`，前端 `localhost:5173`

## 前置要求

- Python 3.11+
- Node.js 20+
- DeepSeek API Key（<https://platform.deepseek.com>）
- Tavily API Key（<https://tavily.com>）— 仅在使用 `web_search` 时需要，缺失时该工具返回明确错误，其它功能不受影响

## 启动

### 1. 后端

```bash
cd backend
cp .env.example .env
# 编辑 .env 填入 DEEPSEEK_API_KEY 和 TAVILY_API_KEY
uv sync   # 或 python -m venv .venv && .venv/bin/pip install -e .
./.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 2. 前端

```bash
cd frontend
npm install
npm run dev
```

打开 <http://localhost:5173>，导航栏包含 **Chat / Skills / Soul / Settings** 四个页面。

## 目录约定

后端启动后会在 `backend/data/` 下创建：

- `app.db` — SQLite（sessions + skills 元数据 + LangGraph checkpoints）
- `skills/<name>/SKILL.md` — 已安装的 skill；可以手动拷贝一个目录进来，Skills 页点"扫描本地"即可入库
- `soul.md` — 你的 Soul 内容，可直接用 IDE 编辑

## 可选：开启 LangSmith 追踪

想在网页上看到每次对话的完整调用链（LLM prompt / response / token 用量 / 工具入参出参 / graph 节点跳转），启用 LangSmith：

1. 打开 <https://smith.langchain.com> 注册账号（GitHub / 邮箱均可）
2. 右上角头像 → **Settings → API Keys → Create API Key**，复制 `lsv2_pt_...`
3. 编辑 `backend/.env`：

   ```bash
   LANGSMITH_TRACING=true
   LANGSMITH_API_KEY=lsv2_pt_你的key
   LANGSMITH_PROJECT=my-assistant
   ```

4. 重启后端，随便发一条消息
5. 回到 <https://smith.langchain.com> → Projects → `my-assistant`，看到一条 trace 点进去即可

关闭时把 `LANGSMITH_TRACING` 改回 `false`。

## 文档

- [PRD](./docs/prd.md)
- [Plan](./docs/plan.md)
- [Backlog](./docs/backlog.md)
