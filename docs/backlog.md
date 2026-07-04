# Personal Assistant · Backlog

> 从 [plan.md](./plan.md) 展开的可勾选任务清单。完成一项 `[ ]` → `[x]` 即可，任何新发现的 TODO 都追加到对应里程碑末尾。

## Legend

- `[ ]` 待办 · `[x]` 已完成 · `[~]` 进行中 · `[!]` 阻塞

---

## M0 · 项目初始化

### 仓库与目录

- [x] 创建 `backend/`、`frontend/` 两个子目录
- [x] 根目录 `.gitignore`（`.env` / `data/` / `node_modules/` / `__pycache__/` / `.venv/` / `dist/`）
- [x] 根目录 `README.md`：写清启动命令与前置要求
- [x] 根目录 `.editorconfig`（可选）

### 后端脚手架

- [x] `backend/pyproject.toml` 声明依赖：`fastapi`, `uvicorn[standard]`, `python-dotenv`, `pydantic-settings`, `langgraph`, `langchain-openai`, `langchain-tavily`, `langgraph-checkpoint-sqlite`
- [x] `backend/.env.example`：`DEEPSEEK_API_KEY=` / `TAVILY_API_KEY=` / `DATA_DIR=./data`
- [x] `backend/app/__init__.py`
- [x] `backend/app/config.py`：`pydantic-settings.BaseSettings` 加载 `.env`
- [x] `backend/app/main.py`：FastAPI 实例 + CORS + `GET /api/health`
- [x] `backend/data/` 目录（含 `.gitkeep`），子目录 `journals/`

### 前端脚手架

- [x] `npm create vite@latest frontend -- --template react-ts`
- [x] 安装 `tailwindcss`, `postcss`, `autoprefixer` 并初始化配置
- [x] 安装 `react-router-dom`, `react-markdown`, `zustand`（或选择性）
- [x] `frontend/vite.config.ts`：`server.proxy` 将 `/api` 转发到 `http://127.0.0.1:8000`
- [x] `frontend/src/App.tsx` 挂上基础路由（`/chat` / `/journals` / `/settings`）

### 验收

- [x] `uvicorn app.main:app --reload` 启动后 `curl /api/health` 返回 `ok`
- [x] `npm run dev` 打开 `http://localhost:5173` 能看到导航

---

## M1 · 后端骨架 · LangGraph + 单轮聊天

### 数据层

- [x] `backend/app/db.py`：初始化 SQLite 连接（`data/app.db`）
- [x] 建表：`sessions(id TEXT PRIMARY KEY, title TEXT, created_date TEXT, updated_at DATETIME, deleted INTEGER DEFAULT 0)`
- [x] `SqliteSaver` 与业务表共库（不同表名前缀 OK）

### Graph

- [x] `backend/app/graph.py`：`ChatOpenAI(base_url="https://api.deepseek.com", model="deepseek-chat")`
- [x] `create_react_agent(llm, tools=[])`（工具留空）
- [x] 绑定 `SqliteSaver` 作为 checkpointer
- [x] 系统提示词初版（占位，M3 再填工具说明）

### API

- [x] `backend/app/routers/chat.py`：`POST /api/chat/stream` (SSE)
- [x] 请求体 `{session_id: str, message: str}` 校验
- [x] 用 `graph.astream_events(v="v2")` 逐 token 推送 `data: ...\n\n`
- [x] `main.py` 挂载路由 + CORS 允许 `http://localhost:5173`

### 验收

- [x] curl 流式请求能看到 token 增量
- [x] 同 `session_id` 二次调用有上下文记忆

---

## M2 · 会话管理 API

### CRUD

- [x] `backend/app/routers/sessions.py`
- [x] `POST /api/sessions` → 生成 uuid，`created_date=today.isoformat()`
- [x] `GET /api/sessions` → 未删除项按 `updated_at DESC`
- [x] `DELETE /api/sessions/:id` → 软删除
- [x] `GET /api/sessions/:id/messages` → 从 checkpointer state 读取 messages

### 增强

- [x] 首条用户消息后异步生成 session `title`（`asyncio.create_task`）
- [x] `/chat/stream` 结束后 `UPDATE sessions SET updated_at`
- [x] 前置校验：`session_id` 不存在时自动创建（幂等）

### 验收

- [x] 3 个 session 分别通话，列表按活跃排序正确
- [x] 切回旧 session 再问一句仍能记忆

---

## M3 · 工具接入 · Search + Journal

### Tavily

- [x] `backend/app/tools/search.py`：`TavilySearch(max_results=5)`
- [x] 无 Key 时优雅报错，不让整个 graph 崩

### Journal 工具

- [x] `backend/app/tools/journal.py`
- [x] `list_journals(date: str | None)` 实现
- [x] `read_journal(date: str, session_id: str)` 实现
- [x] `write_journal(content, mode, date=None, session_id=None)` 实现
- [x] 路径穿越校验（拒绝 `..`、拒绝绝对路径）
- [x] 目录不存在自动创建
- [x] 默认参数取自当前 session 的 `created_date` 与 `session_id`（通过 `RunnableConfig["configurable"]` 注入）

### Graph 更新

- [x] `graph.py` 挂载 4 个工具
- [x] 更新系统提示词说明工具用途 + 当前日志路径
- [x] SSE 事件流中包含 `tool_call` / `tool_result` 事件（前端消费）

### 验收

- [x] "搜索今天新闻并写入日志" → 文件出现
- [x] "读一下今天日志" → 读取正确

---

## M4 · 前端 · Chat 页

### 基础

- [x] `src/api/client.ts`：`fetch` 封装 + SSE 消费函数（POST + `getReader()`）
- [x] `src/store/session.ts`：sessions 列表、当前 session、messages 状态

### 组件

- [x] `src/components/Sidebar.tsx`：session 列表 + 新建 + 删除 + 选中态
- [x] `src/components/MessageList.tsx`：user / assistant 气泡 + `react-markdown`
- [x] `src/components/ToolCallCard.tsx`：可折叠展示 tool 名 / 入参 / 结果摘要
- [x] `src/components/Composer.tsx`：多行输入 + Cmd/Ctrl+Enter 发送

### 页面

- [x] `src/pages/Chat.tsx`：Sidebar + MessageList + Composer 三栏
- [x] 切换 session 拉 `/api/sessions/:id/messages` 回放
- [x] 流式接收 token 时增量渲染最后一条 assistant 消息

### 验收

- [x] 从空 session 发消息 → 打字机效果
- [x] 刷新页面 → 消息完整回放
- [x] 工具调用卡片正常展开/折叠

---

## M5 · ~~前端 · Journals 页~~（已废弃）

> 已放弃：LangGraph 的 checkpointer 已把每次对话的完整过程（messages / tool_calls / tool_results）写在 SQLite（`data/app.db` 的 `checkpoints` / `writes` 表）里，Chat 页 `GET /api/sessions/:id/messages` 回放已经覆盖"查看对话详细过程"的需求。相关 journal 工具、路由、前端页面全部移除。

### 已废弃项（保留以备回顾）

- [~] ~~`backend/app/routers/journals.py`~~（已删除）
- [~] ~~`backend/app/tools/journal.py`~~（已删除）
- [~] ~~`src/pages/Journals.tsx`~~（已删除）
- [~] ~~`src/components/JournalTree.tsx` / `MarkdownEditor.tsx`~~（已删除）
- [~] ~~Chat 页"跳转到日志"按钮~~（已移除）

---

## M5' · Skills 系统（本轮新增）

> 详细设计见 [prd.md §3.5](./prd.md)、[plan.md M5](./plan.md)。

### 依赖

- [x] `pyproject.toml` 新增依赖：`pyyaml>=6.0`（解析 SKILL.md frontmatter）
- [x] 确认 `httpx>=0.27` 已在依赖里（fetcher 用它下载）

### DB

- [x] `backend/app/db.py`：新建 `skills` 表 DDL
  - 字段：`name TEXT PRIMARY KEY, description TEXT NOT NULL, source TEXT NOT NULL, source_url TEXT, enabled INTEGER NOT NULL DEFAULT 1, status TEXT NOT NULL DEFAULT 'active', installed_at DATETIME NOT NULL, updated_at DATETIME NOT NULL`
- [x] 启动时自动 `CREATE TABLE IF NOT EXISTS`

### Loader（`backend/app/skills/loader.py`）

- [x] `parse_skill_markdown(text: str) -> {manifest: dict, prompt: str}` 解析 frontmatter
- [x] 校验：`name`、`description` 非空；`name` 必须匹配 `^[a-z0-9][a-z0-9-]*$`
- [x] user-installed 时强制忽略 `tools` 字段
- [x] `save_skill(manifest, prompt, source, source_url) -> row`：
  - 写 `data/skills/{name}/SKILL.md`（存原始文本，含 frontmatter）
  - upsert `skills` 表（`installed_at` / `updated_at`）
- [x] `list_skills()` / `get_skill(name)` / `set_skill_enabled(name, enabled)` / `update_skill(name, ...)` / `delete_skill(name)`
- [x] `load_active_skill_prompts() -> list[{name, description, prompt}]`：供 `pre_model_hook` 用

### Fetcher（`backend/app/skills/fetcher.py`）

- [x] `async def fetch_skill_markdown(url: str) -> str`
- [x] 支持 GitHub `blob/` 自动转换为 `raw.githubusercontent.com`
- [x] 支持 GitHub `tree/<branch>/<path>` 目录 → 拼 `raw/<branch>/<path>/SKILL.md`
- [x] 支持 raw 直链
- [x] 超时 10s，`Content-Length` 或流式累计限制 100KB
- [x] 错误码：`INVALID_URL / TIMEOUT / TOO_LARGE / NOT_FOUND / FETCH_ERROR`

### Tool（`backend/app/tools/skills.py`）

- [x] `install_skill_from_url(url: str) -> dict` async tool
- [x] 内部调用 fetcher + loader
- [x] 返回 `{name, description, source, status, preview}`；冲突时返回 `{error: "SKILL_EXISTS", existing: {...}}` 供 agent 转述
- [x] `parse_docstring=True`，docstring 说明用法

### Graph（`backend/app/graph.py`）

- [x] tools 追加 `install_skill_from_url`
- [x] 实现 `pre_model_hook(state) -> {"llm_input_messages": [...]}`：
  - `os.getenv("SKILL_HOOK_MODE", "inline") == "inline"` 时走全量注入
  - 读 active skills → 拼 XML 段追加到 SystemMessage
  - 保留 non-system messages 原样
- [x] `create_react_agent(llm, tools, pre_model_hook=..., checkpointer=..., prompt=SYSTEM_PROMPT)`

### 内置 seed skill

- [x] `backend/app/skills/builtin/weekly-review/SKILL.md`
- [x] 启动时若 `skills` 表无同名条目 → 拷贝到 `data/skills/weekly-review/SKILL.md` 并插入 DB（`source='builtin'`）
- [x] builtin skill 不可删（loader 层面校验）

### Router（`backend/app/routers/skills.py`）

- [x] `GET /api/skills` → 列表（不含 prompt 全文）
- [x] `GET /api/skills/:name` → 详情（含 prompt / manifest）
- [x] `POST /api/skills/install {url}` → 200 成功 / 409 SKILL_EXISTS / 400 校验失败
- [x] `PATCH /api/skills/:name {enabled?, description?, prompt?}` → builtin 只允许 enabled
- [x] `DELETE /api/skills/:name` → builtin 拒绝
- [x] 所有路由统一错误响应 `{error, detail}`

### `main.py`

- [x] 挂载 `skills_router`
- [x] 启动时调用 `ensure_builtin_skills()`

### 前端 API 层

- [x] `src/api/client.ts` 新增 5 个方法 + `Skill` / `SkillDetail` 类型
- [x] 冲突 409 时把 `existing` payload 抛给调用方，供弹窗使用

### 前端 UI

- [x] `src/App.tsx`：顶部导航加 `Skills` 入口，加 `<Route path="/skills">`
- [x] `src/components/SkillCard.tsx`
  - 展示：name、description（clamp 2 行）、source badge、`updated_at`
  - 操作：启停开关、"卸载"按钮（builtin 灰掉）
  - 点击卡片主体 → 触发详情抽屉
- [x] `src/components/SkillInstallForm.tsx`
  - URL 输入 + Install 按钮
  - 加载中 spinner，成功 toast，失败提示
  - 409 冲突 → 弹窗三选一（覆盖 / 重命名 / 取消）
- [x] `src/pages/Skills.tsx`
  - Install 表单（顶部）
  - SkillCard 网格
  - 空态："在 Chat 说'帮我装 xxx skill'或在上方输入 URL"
  - 详情抽屉：manifest 字段表 + prompt 全文（builtin 只读，其他可编辑保存）
- [x] Chat 侧边栏底部徽章："已启用 N 个 skill"（点击跳 `/skills`）

### 验收

- [x] 后端 `POST /api/skills/install` 用真实 GitHub URL 成功装入（错误路径已验证；真实 URL 待用户实际尝试）
- [ ] Chat 里 agent 调 `install_skill_from_url` 装入，前端 Skills 页刷新可见（需要用户在 chat 里实际触发）
- [ ] weekly-review 装入后，说"总结本周" agent 按 skill 指令响应（需要用户实际触发）
- [ ] Skills 页禁用后，下一轮对话 SystemPrompt 不含该 skill 段（可开 LangSmith 或 log 验证）
- [ ] 重名安装 → 409，Skills 页三选一弹窗，Chat 里 agent 转述

---

## M6 · 前端 · Settings 页

### 后端

- [x] `backend/app/routers/settings.py`
- [x] `GET /api/settings` 返回两个 Key 的 `configured`/`missing`
- [x] `POST /api/settings/test` 分别 ping DeepSeek 与 Tavily
- [x] 超时保护（5s 内返回）

### 前端

- [x] `src/pages/Settings.tsx`：两张状态卡 + 测试按钮
- [x] 显示说明文字："修改 Key 请编辑 `backend/.env` 后重启后端"
- [x] 测试中 spinner + 结果 badge

### 验收

- [x] 错误 Key → 测试红色
- [x] 正确 Key → 测试绿色

---

## M7 · 打磨与收尾

### 用户体验

- [x] SSE 中断/超时的前端 toast
- [x] 后端 500 的统一错误响应结构 `{error, detail}`
- [x] session 切换 skeleton
- [x] Journals 加载中占位
- [x] 空态引导文案（无 session / 无日志）
- [x] `Cmd+K` 新建会话
- [x] `Cmd+/` 聚焦输入框

### 代码质量

- [ ] `ruff` + `mypy` 配置进 `pyproject.toml`
- [ ] `eslint` + `prettier` 配置进 `package.json`
- [ ] 关键路径手动 e2e 走查记录到 `docs/smoke-test.md`

### 文档

- [ ] `README.md` 补：截图、常见问题、依赖版本
- [ ] `docs/architecture.md`（可选）：一张 sequence 图说明消息流转

### 验收

- [ ] 隔一天回看，零文档跑通"配置 → 建会话 → 搜索并写日志 → 关闭 → 打开 → 续聊"

---

## 待评估（Out of MVP · Icebox）

- [ ] 多用户系统 + 登录
- [ ] 日志 RAG / 向量检索
- [ ] 附件上传（图片、PDF）
- [ ] Docker Compose 一键部署
- [ ] 移动端布局
- [ ] Agent 长期记忆 / memory tool
- [ ] 更多 LLM provider（OpenAI / Anthropic / 本地 Ollama）
- [ ] 更多搜索 provider（SerpAPI / Serper）
