# Personal Assistant · PRD

> 基于 LangGraph 的个人助理。MVP 已跑通"配置 → 聊天 → 联网搜索 → 多会话切换"闭环；本轮扩展 Skills 系统，让 agent 具备可安装、可复用的能力单元。

## 1. 技术栈

| 层 | 选型 |
| --- | --- |
| 前端 | React 18 + Vite + TypeScript + Tailwind CSS |
| 后端 | Python 3.11+ · FastAPI · LangGraph |
| LLM | DeepSeek（`deepseek-chat`，通过 OpenAI 兼容协议） |
| 搜索 | Tavily（`langchain-tavily`） |
| 存储 | SQLite（`sessions` 表 + `skills` 表 + LangGraph `checkpoints` / `writes`） + 本地文件夹 `./data/skills/{name}/SKILL.md` |
| 密钥 | `.env` 文件（DeepSeek / Tavily API Key），改动需重启后端 |
| 通信 | REST（配置 / 会话 / Skills CRUD） + SSE（流式聊天） |
| 观测 | 可选 LangSmith 追踪（`LANGSMITH_TRACING=true` 打开） |

## 2. 目录结构

```text
my-assistant/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI 入口
│   │   ├── config.py            # 读取 .env（+ load_dotenv 注入 os.environ）
│   │   ├── graph.py             # LangGraph 定义（含 pre_model_hook 注入 skill prompt）
│   │   ├── tools/
│   │   │   ├── search.py        # Tavily 搜索工具
│   │   │   └── skills.py        # install_skill_from_url 工具
│   │   ├── skills/
│   │   │   ├── loader.py        # 读取 SKILL.md + frontmatter，写入 data/skills/
│   │   │   └── fetcher.py       # GitHub / raw URL 下载
│   │   ├── routers/
│   │   │   ├── chat.py          # POST /chat/stream
│   │   │   ├── sessions.py      # session CRUD + /messages
│   │   │   ├── skills.py        # /skills CRUD + install
│   │   │   └── settings.py      # /settings
│   │   └── db.py                # SQLite + AsyncSqliteSaver checkpointer
│   ├── data/
│   │   ├── app.db
│   │   └── skills/
│   │       └── weekly-review/
│   │           └── SKILL.md
│   ├── .env
│   ├── .env.example
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── pages/
│   │   │   ├── Chat.tsx
│   │   │   ├── Skills.tsx       # ★ 新增
│   │   │   └── Settings.tsx
│   │   ├── components/
│   │   │   ├── Sidebar.tsx
│   │   │   ├── MessageList.tsx
│   │   │   ├── ToolCallCard.tsx
│   │   │   ├── Composer.tsx
│   │   │   ├── SkillCard.tsx    # ★ 新增
│   │   │   └── SkillInstallForm.tsx  # ★ 新增
│   │   ├── api/client.ts
│   │   └── App.tsx
│   ├── package.json
│   └── vite.config.ts
└── docs/{prd,plan,backlog}.md
```

## 3. 功能需求

### 3.1 配置（Settings 页）

- 页面只读展示当前 `.env` 加载状态：DeepSeek Key / Tavily Key 是否已配置。
- 提供"测试连接"按钮，后端分别 ping DeepSeek 和 Tavily。
- 不在 UI 内编辑 Key —— 用户直接改 `backend/.env` 然后重启 `uvicorn`。
- 首次运行若缺失必需 Key，后端启动时打印明确错误并拒绝 `/chat/stream`。

### 3.2 会话（Chat 页）

- 侧边栏列出所有历史 session（按最近活跃排序），点击加载对应 thread 继续对话。
- "新建会话"按钮：生成新的 `thread_id` (uuid)，切换到空聊天界面。
- 主区域流式渲染 AI 回复（SSE）；用户消息发送即时上屏。
- 工具调用可视化：显示 `web_search` / `install_skill_from_url` 的调用参数与结果摘要（可折叠）。
- 支持删除会话（软删除即可）。
- **每次对话的完整过程**（messages / tool_calls / tool_results）由 LangGraph checkpointer 存于 SQLite `checkpoints` / `writes` 表，Chat 页 `GET /api/sessions/:id/messages` 回放。

### 3.3 ~~日志（Journals）~~ 已废弃

原设计的"agent 写 Markdown 日志"能力已移除。理由：LangGraph checkpointer 天然保存了每次对话的完整过程，Chat 页历史回放已经覆盖"查看对话详细过程"的需求，无需额外的 journal 工具与页面。

### 3.4 LangGraph Agent

- 采用 `create_react_agent`：`agent → tools → agent` ReAct 循环。
- 系统提示词：说明助理身份 + 当前可用工具列表。
- **`pre_model_hook`**：进入 agent 节点前，把所有 `status='active'` 的 skill 的完整 prompt 拼到 SystemPrompt 尾部（详见 §3.5.4）。
- 工具集：
  - `web_search(query)` — Tavily 网页搜索
  - `install_skill_from_url(url)` — 从 GitHub / raw URL 安装 skill
- 使用 `AsyncSqliteSaver` 作为 checkpointer，`thread_id = session_id`。

### 3.5 Skills 系统（本轮新增）

#### 3.5.1 概念

Skill 是一个"能力模块"——一份 Markdown 文件，头部 frontmatter 声明元信息，主体是给 LLM 的执行指令。示例：

```markdown
---
name: weekly-review
version: 0.1.0
description: |
  帮用户回顾本周对话，输出周报大纲。
  当用户提到"周报/本周总结/weekly review"时应激活。
source: url                    # url | builtin | agent
source_url: https://github.com/xxx/skills/blob/main/weekly-review/SKILL.md
triggers:
  - keywords: ["周报", "本周总结", "weekly review"]
tools: []                      # 仅 builtin skill 可声明；user-installed 强制空数组
---

你正在执行 weekly-review skill。步骤：
1. 回顾本 session 前 N 条消息
2. 按主题聚合（工作 / 学习 / 生活）
3. 输出 markdown 大纲，每条 ≤ 30 字
```

形态混合：**所有 skill 均可提供 prompt**；`tools` 字段仅内置 skill 生效，user-installed 加载时被忽略，防止远程加载的 skill 执行任意 Python 代码。

#### 3.5.2 存储

- 目录：`backend/data/skills/{skill_name}/SKILL.md`（source of truth）。
- SQLite 新表：

  ```sql
  CREATE TABLE skills (
    name         TEXT PRIMARY KEY,
    description  TEXT NOT NULL,
    source       TEXT NOT NULL,           -- url | builtin | agent
    source_url   TEXT,                    -- 仅 source=url
    enabled      INTEGER NOT NULL DEFAULT 1,
    status       TEXT NOT NULL DEFAULT 'active',  -- active | disabled
    installed_at DATETIME NOT NULL,
    updated_at   DATETIME NOT NULL
  );
  ```

- SKILL.md 是权威内容，DB 仅做索引/状态。

#### 3.5.3 安装方式

**两种入口，同一后端下载解析流程**。**默认直接启用**（无 pending 步骤）。

**方式 A · Chat 中让 agent 安装**

用户："帮我装一下 <https://github.com/foo/skills/tree/main/weekly-review>"

Agent 调用工具：

```python
install_skill_from_url(url: str) -> dict
# 返回: {"name": ..., "description": ..., "source": "url", "status": "active"}
```

后端执行：

1. 解析 URL 类型
   - GitHub 仓库 URL（含 `tree/` 路径）→ 用 GitHub API 拉取子目录 `SKILL.md`
   - GitHub raw URL（含 `raw.githubusercontent.com` 或 blob 转 raw）→ 直接 HTTP GET
2. 下载 SKILL.md（超时 10s，体积上限 100KB）
3. 解析 frontmatter（校验 `name` / `description` 非空，`tools` 字段强制置空）
4. 写入 `data/skills/{name}/SKILL.md`，插入 skills 表，`enabled=1, status='active'`
5. 名字冲突 → 返回错误码 `SKILL_EXISTS`，agent 转述给用户，让用户在 Skills 页决定覆盖或重命名

**方式 B · Skills 页手动 Install**

- 页面顶部输入框 + "Install" 按钮
- 前端 `POST /api/skills/install` `{url}` → 后端复用同一 loader
- 成功后即时刷新 Skills 列表
- 名字冲突 → 弹窗让用户选"覆盖 / 重命名 / 取消"

**Icebox（暂不做）**：本地文件上传、zip 包、marketplace 目录、订阅更新。

#### 3.5.4 触发方式（方案 A · 一阶段全量注入）

`pre_model_hook` 在每次进入 agent 节点前：

1. 从 SQLite 查询所有 `status='active'` 的 skill
2. 读取每个 skill 的 SKILL.md 内容
3. 拼成一段 XML 结构塞到 SystemPrompt 尾部：

   ```
   <available_skills>
   <skill name="weekly-review">
   ## 描述
   帮用户回顾本周对话...

   ## 指令
   你正在执行 weekly-review skill。步骤：
   1. ...
   </skill>
   <skill name="code-explain">
   ...
   </skill>
   </available_skills>

   当用户意图匹配某个 skill 时，遵循该 skill 的指令执行；否则正常回复。
   ```

4. LLM 一次调用即可产出最终回复，无需额外工具跳转

**取舍**：一阶段延迟低、实现简单，代价是每次对话都为所有 skill 付 token。适合 skill 数量 ≤ 10 的场景。**MVP 阶段选此方案**。

**未来切换空间**：预留 `SKILL_HOOK_MODE=inline|lookup` 环境变量。当 skill 增多需要切换到"目录卡片 + `get_skill(name)` 工具"的两阶段方案时，只需实现另一个 `pre_model_hook` 并注册 `get_skill` 工具，**图结构不变**（Icebox）。

#### 3.5.5 UI（新增 `/skills` 页）

- 顶部导航：**Chat / Skills / Settings**
- Skills 页布局：
  - **顶部区域**：`Install from URL` 输入框 + Install 按钮
  - **列表区域**：SkillCard 网格
    - 字段：name、description（截断 2 行）、source badge（url / builtin / agent）、启停开关、更新时间
    - 点击卡片 → 详情抽屉：manifest 字段表 + prompt 全文（builtin 只读，其他可编辑）
    - 卡片操作：启用 / 禁用 / 卸载
  - **空态**："在 Chat 说'帮我装 xxx skill'或在上方输入 URL"
- Chat 侧边栏底部：只读徽章 "已启用 N 个 skill"，点击跳 `/skills`

#### 3.5.6 安全边界

1. **user-installed skill 的 `tools` 字段永远被忽略**，只有 `source='builtin'` 的 skill 可声明工具白名单。
2. **prompt injection 风险**：skill prompt 会拼进 SystemPrompt，恶意 skill 可能诱导 agent 泄漏历史 / 调用其他工具。缓解：
   - Skills 页 SkillCard 明显展示 source badge，用户能看到来源
   - 点开详情能看到完整 prompt 全文，鼓励安装前 review
   - `install_skill_from_url` 在返回给用户时，除 name/description 外还附带 prompt 全文预览
3. **下载限制**：URL 请求超时 10s，SKILL.md 体积上限 100KB。
4. **URL 白名单**：MVP 不做，UI 提示"仅安装可信来源"。

#### 3.5.7 名字冲突处理

- 后端 `install_skill_from_url` / `POST /api/skills/install` 检测重名 → 返回 `409 { error: "SKILL_EXISTS", existing: {...} }`
- Agent 场景：转述给用户"已存在同名 skill，请到 Skills 页处理"
- Skills 页场景：弹窗三选一（覆盖 / 重命名 / 取消）；覆盖时保留 `enabled` 状态

## 4. API 契约

```text
GET    /api/settings                      → { deepseek, tavily, deepseek_model, data_dir }
POST   /api/settings/test                 → { deepseek: {ok, message}, tavily: {ok, message} }

GET    /api/sessions                      → [{ id, title, created_date, updated_at }]
POST   /api/sessions                      → { id, created_date }
DELETE /api/sessions/:id
GET    /api/sessions/:id/messages         → [{ role, content, tool_calls?, tool_name? }]

POST   /api/chat/stream                   { session_id, message }        # SSE

GET    /api/skills                        → [{ name, description, source, source_url, enabled, status, updated_at }]
GET    /api/skills/:name                  → { name, description, source, source_url, prompt, manifest, ... }
POST   /api/skills/install                { url }                        → { name, ..., preview }
PATCH  /api/skills/:name                  { enabled?, description?, prompt? }   # builtin 只允许改 enabled
DELETE /api/skills/:name                                                  # builtin 不可删
```

## 5. 非目标（MVP 明确不做）

- 多用户 / 登录鉴权（**默认单机单用户，绑定 127.0.0.1**）
- UI 内编辑 API Key（直接改 `.env` 重启）
- RAG / 向量检索
- 图片、语音、附件上传
- 手机端适配、PWA
- Docker / 云部署脚本
- Skill 版本管理、依赖、订阅更新、marketplace
- Skill 两阶段加载（`get_skill` 工具，见 §3.5.4 Icebox）
- User-installed skill 声明并执行 Python 工具

## 6. 里程碑

- **M1 后端骨架** ✅ FastAPI + SQLite + LangGraph agent + `/chat/stream`
- **M2 会话管理** ✅ session CRUD + 历史回放 + 标题生成
- **M3 工具接入** ✅ Tavily 搜索接入（原计划的 journal 工具已废弃）
- **M4 前端骨架** ✅ Chat / Settings 页 + SSE 消费 + 工具卡片
- **M5 Skills 系统** 🟡 **本轮**
  - 后端：`skills` 表、SKILL.md loader、`install_skill_from_url` 工具、`pre_model_hook` 注入 skill prompt、`/api/skills/*` 路由
  - 前端：`/skills` 页 + Install 表单 + SkillCard + 详情抽屉 + 启停/卸载 + Chat 侧边栏徽章
  - 内置 seed skill（如 `weekly-review`）验证链路
  - 验收：
    1. 在 Chat 里说"帮我装 <某 GitHub URL>" → Skills 页立即出现新 skill
    2. Skills 页手动输入 URL 走同一路径
    3. 下一轮对话说"总结本周" → agent 自动按 weekly-review 指令执行
    4. Skills 页禁用 skill 后，下一轮对话不再触发
- **M6 打磨**（可选）：错误提示、加载态、SSE 中断处理、代码质量工具
