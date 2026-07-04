# Personal Assistant · 实施计划（Plan）

> 基于 [prd.md](./prd.md) 拆分的可执行里程碑。每个里程碑都是"能跑起来的一小步"，完成后有明确的验收标准，方便随时中断/续做。

---

## M0 · 项目初始化 ✅

**目标**：搭好前后端空壳工程，`uvicorn` 与 `vite` 都能启动。

- [x] 建立仓库根目录结构：`backend/`、`frontend/`、`docs/`
- [x] `backend/pyproject.toml`：`fastapi`, `uvicorn[standard]`, `python-dotenv`, `pydantic-settings`, `langgraph`, `langchain-openai`, `langchain-tavily`, `langgraph-checkpoint-sqlite`
- [x] `backend/.env.example` 模板（`DEEPSEEK_API_KEY=` / `TAVILY_API_KEY=` / `DATA_DIR=./data`）
- [x] `backend/app/main.py`：最小 FastAPI app，`GET /api/health → {"status":"ok"}`
- [x] `backend/app/config.py`：`pydantic-settings` 加载 `.env`，缺失时打印警告不崩溃
- [x] `frontend/` 用 `npm create vite@latest -- --template react-ts`，装 `tailwindcss` + `react-router-dom`
- [x] `frontend/vite.config.ts`：`/api` 代理到 `http://127.0.0.1:8000`
- [x] 根目录 `README.md`：写清"启动步骤"
- [x] `.gitignore`：`.env`、`data/`、`node_modules/`、`__pycache__/`、`.venv/`

---

## M1 · 后端骨架 · LangGraph + 单轮聊天 ✅

**目标**：可以通过 API 与 DeepSeek 对话（无工具、无历史）。

- [x] `backend/app/db.py`：初始化 SQLite（表：`sessions(id, title, created_date, updated_at, deleted)`；`AsyncSqliteSaver` 用同库）
- [x] `backend/app/graph.py`：
  - `ChatOpenAI(base_url="https://api.deepseek.com", model="deepseek-chat")`
  - `create_react_agent(llm, tools=[])`
  - 绑定 `AsyncSqliteSaver` 作为 checkpointer
- [x] `backend/app/routers/chat.py`：`POST /api/chat/stream` SSE
- [x] `backend/app/main.py` 挂载路由 + CORS

---

## M2 · 会话管理 API ✅

**目标**：会话的增删查列表齐全，历史消息可回放。

- [x] `backend/app/routers/sessions.py` CRUD
- [x] 首条用户消息后异步生成 session `title`
- [x] `/chat/stream` 结束后更新 `updated_at`

---

## M3 · 工具接入 · Tavily 搜索 ✅

**目标**：Agent 能调用 Tavily 搜索联网检索信息。

- [x] `backend/app/tools/search.py`：包装 `TavilySearch(max_results=5)` async tool
- [x] `graph.py`：`tools=[web_search]`；系统提示词说明工具用途
- [x] 通过 `RunnableConfig["configurable"]` 注入 `session_id`

> ~~原计划的 `list_journals` / `read_journal` / `write_journal` 工具已废弃~~：checkpointer 已保存完整对话过程，Chat 页历史回放覆盖"查看对话详细过程"的需求。

---

## M4 · 前端 · Chat 页 ✅

**目标**：核心聊天 UI 打通，能用。

- [x] `src/App.tsx`：路由骨架（`/chat`、`/settings`）+ 顶部导航
- [x] `src/api/client.ts`：`fetch` + `getReader()` 消费 SSE
- [x] `src/pages/Chat.tsx`：Sidebar / MessageList / Composer 三栏
- [x] 工具调用卡片可折叠
- [x] `zustand` 状态管理，切换 session 拉 `/api/sessions/:id/messages` 回放

---

## M5 · Skills 系统 🟡（本轮）

**目标**：让 agent 支持可安装、可复用的 Skill 模块。Chat 中让 agent 装、Skills 页手动装两条路径同源；已启用的 skill prompt 通过 `pre_model_hook` 一阶段全量注入到 SystemPrompt。

### 后端

- [ ] `backend/app/db.py`：新增 `skills` 表（`name PK / description / source / source_url / enabled / status / installed_at / updated_at`）
- [ ] `backend/app/skills/loader.py`：SKILL.md frontmatter 解析（yaml + 正文）+ 写入 `data/skills/{name}/SKILL.md` + upsert `skills` 表；user-installed 强制忽略 `tools` 字段
- [ ] `backend/app/skills/fetcher.py`：
  - 判定 URL 类型（GitHub tree 目录 / raw 直链）
  - HTTP GET SKILL.md，超时 10s，体积上限 100KB
- [ ] `backend/app/tools/skills.py`：定义 `install_skill_from_url(url) -> dict` async tool
- [ ] `backend/app/graph.py`：
  - 挂载 `install_skill_from_url` 到 tools
  - 实现 `pre_model_hook`：查询 `status='active'` 的 skill → 读 SKILL.md → 拼 `<available_skills>...</available_skills>` XML 段追加到 SystemPrompt
  - 预留 `SKILL_HOOK_MODE` env（默认 `inline`）
- [ ] `backend/app/routers/skills.py`：
  - `GET /api/skills` 列表
  - `GET /api/skills/:name` 详情（含 prompt / manifest）
  - `POST /api/skills/install {url}` 复用 loader
  - `PATCH /api/skills/:name` 修改 enabled / description / prompt（builtin 只允许 enabled）
  - `DELETE /api/skills/:name`（builtin 不可删）
  - 名字冲突返回 `409 {error: "SKILL_EXISTS", existing: {...}}`
- [ ] 内置 seed skill：`backend/app/skills/builtin/weekly-review/SKILL.md`，启动时如 DB 不存在则灌入
- [ ] `main.py` 挂载 skills 路由

### 前端

- [ ] `src/App.tsx`：顶部导航加 `Skills` 入口，加 `/skills` 路由
- [ ] `src/api/client.ts`：新增 `listSkills / getSkill / installSkill / patchSkill / deleteSkill`
- [ ] `src/components/SkillCard.tsx`：name / description / source badge / 启停开关 / 更新时间 / 卸载
- [ ] `src/components/SkillInstallForm.tsx`：Install URL 输入 + 按钮 + 冲突弹窗三选一
- [ ] `src/pages/Skills.tsx`：顶部 Install 表单 + SkillCard 网格 + 空态引导 + 详情抽屉（manifest 表 + prompt 全文）
- [ ] Chat 侧边栏底部：只读徽章 `已启用 N 个 skill`，点击跳 `/skills`

### 验收

- [ ] 在 Chat 里说"帮我装 <GitHub URL>" → 后端触发 `install_skill_from_url` → Skills 页立即出现
- [ ] Skills 页手动输入 URL 走同一 loader 路径
- [ ] 装了 `weekly-review` 后说"总结本周" → agent 按 skill 指令输出周报大纲
- [ ] Skills 页禁用 skill → 下一轮对话不再触发（SystemPrompt 里不含该 skill 段）
- [ ] 重名安装 → 后端 409，Skills 页弹窗三选一，Chat 里转述

---

## M6 · Settings 页 ✅

**目标**：可视化 `.env` 加载状态 + 连通性测试。

- [x] `backend/app/routers/settings.py`：`GET /api/settings` + `POST /api/settings/test`
- [x] `src/pages/Settings.tsx`：状态徽标 + 测试按钮

---

## M7 · 打磨 ✅（UX 部分）

- [x] SSE 错误 toast、后端 500 结构化错误
- [x] 切换 session skeleton、空态引导
- [x] Cmd+K 新建、Cmd+/ 聚焦
- [ ] `ruff` + `mypy` 配置（延后）
- [ ] `eslint` + `prettier` 配置（延后）
- [ ] `docs/smoke-test.md`（延后）

---

## 依赖关系与并行度

```text
M0 ─► M1 ─► M2 ─► M3 ─► M4 ─► M6 / M7 ✅
                                    │
                                    └─► M5 · Skills 系统 🟡
                                          ├─ 后端：DB / loader / fetcher / tool / hook / API
                                          └─ 前端：Skills 页 / SkillCard / Install 表单 / 徽章
```

M5 后端与前端可并行推进；后端先落 API 契约，前端可用 mock 数据先行开发页面。

---

## 后续（Out of MVP · Icebox）

- Skill 两阶段加载（`get_skill(name)` 工具，`SKILL_HOOK_MODE=lookup`）
- Skill 版本 / 依赖 / 订阅更新 / marketplace
- Skill 本地文件上传、zip 包
- User-installed skill 声明并执行 Python 工具（需要沙箱）
- 多用户 + 登录
- 日志 / 消息 RAG
- 附件上传（图片、PDF 摘要）
- Docker Compose 一键部署
- 移动端布局
- Agent 长期记忆 / memory tool
