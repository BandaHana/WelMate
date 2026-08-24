# WelMate 财伴

> 成长陪伴式个人理财助手（AI Agent）

技术形态：**AI Agent** ｜ 部署形态：**云端 SaaS** ｜ 技术基座：**金融垂类专属大模型**

目标群体：零基础用户 · 技能提升者 · 行情追踪者

---

## 一、项目简介

WelMate（财伴）是一个「对话交互 + 引导推荐」双模驱动的个人理财学习助手，前后端分离，`main.py` 一键同时拉起 FastAPI 后端与 Streamlit 前端。

首次进入会触发一次约 6–8 题的**自适应定级测试**，按答题情况在 **L1 零基础 ～ L3 进阶**（每 0.5 一档）之间定位你的起点；结果只存在你自己的浏览器里，用于各页面预选适合当前阶段的内容，也可随时在侧边栏「重新测试」。

共四个学习模块，覆盖从零基础到投资实操的学习闭环：

| 模块 | 说明 | 状态 |
|------|------|------|
| **基础理财认知** | 半引导式 AI 知识学习 + DeepSeek 智能问答，**710 条知识库已全量入库 SQLite** | 已接入知识库+数据库 |
| **进阶理财学习** | B 站金融学习视频库（51 个），按等级/主题/关键词筛选并预选 | 已接入 |
| **模拟案例判断** | 复盘历史金融案例、作答评分 | 后端有，前端占位 |
| **理财决策辅助** | 模拟买卖时机分析、研报解析 | 后端有，前端占位 |

---

## 二、技术栈

- **后端**：FastAPI + SQLAlchemy + OpenAI-兼容客户端（DeepSeek）
- **前端**：Streamlit（多页导航）
- **存储**：SQLite（知识库四张结构化表，启动时自动从 JSONL 全量入库）
- **依赖管理**：`venv` + `pip` / `uv`（见 `pyproject.toml`）

---

## 三、快速启动

### 1. 使用 uv 安装依赖

```bash
uv sync
```

> 如果没有安装 uv：
> ```bash
> pip install uv
> ```
> 然后再执行 `uv sync`。
>
> 不用 uv 的备选：
> ```bash
> python3 -m venv .venv
> .venv/bin/pip install fastapi uvicorn[standard] streamlit httpx python-dotenv sqlalchemy openai
> ```

### 2. 配置环境变量（可选）

`.env`（参照 `backend/config.py`），关键项：

```bash
DEEPSEEK_API_KEY=你的key       # 可选：前端未输入 Key 时的后端兜底
DEFAULT_MODEL=deepseek-v4-flash
DEFAULT_REASONING_EFFORT=medium
API_PORT=8000
STREAMLIT_PORT=8501
```

### 3. 一键启动

```bash
uv run python main.py
# 也可以简写为（uv 会自动用项目 Python 执行 .py 脚本）：
uv run main.py
```

`main.py` 会自动：
- 用 uv 环境中的 Python 启动 **uvicorn 后端**（端口 8000，带 `--reload`）
- 用同一解释器启动 **Streamlit 前端**（端口 8501）

启动后访问两个地址：

| 服务 | 地址 |
|------|------|
| 前端页面 | http://localhost:8501 |
| 后端 API | http://localhost:8000/docs （Swagger 文档） |
| 健康检查 | http://localhost:8000/ |

---

## 四、项目结构

```
.
├── main.py                        # 一键启动入口（同时拉起前后端）
├── pyproject.toml                 # 依赖清单
├── backend/
│   ├── app.py                     # FastAPI 应用入口，注册 6 组路由，启动时建表+入库
│   ├── config.py                  # 配置（读 .env）
│   ├── database.py                # SQLAlchemy 引擎 + 建表
│   ├── models.py                  # 知识库四张结构化表模型
│   ├── seed_knowledge.py          # JSONL → SQLite 全量入库（幂等）
│   ├── services/llm.py            # DeepSeek 大模型封装（流式/非流式）
│   └── modules/
│       ├── learning/              # 模块1：基础认知 + 模块2视频接口
│       │   ├── knowledge.py       # 知识库 loader（从数据库查询）
│       │   ├── knowledge_base/    # 知识库原始源（all_knowledge_base.jsonl，710 条）
│       │   ├── data/              # B 站金融视频数据（bilibili_finance_learning_videos_all.json）
│       │   ├── data.py            # 视频数据加载/筛选
│       │   └── router.py          # /recommend /chat /videos
│       ├── advanced/              # （旧）博主文章 /posts，当前前端未使用
│       ├── simulation/            # 模块3：模拟判断
│       ├── decision/              # 模块4：决策辅助
│       ├── assessment/            # 用户定级测试（/question /grade，无状态自适应抽题判分）
│       │   ├── questions.py       # 从知识库 quiz 字段解析选择题（82 道）
│       │   └── router.py
│       └── chat/                  # 智能对话（DeepSeek）
└── frontend/
    ├── app.py                     # Streamlit 多页导航 + 首次定级弹窗编排
    ├── components.py              # 公共 UI 组件、定级弹窗、等级持久化（query param + localStorage）
    └── pages/                     # 4 个页面
```

---

## 五、知识库接入说明（模块1）

第一模块已从「写死的 5 条占位内容」升级为 **JSONL → SQLite 全量入库** 的完整链路：

```
backend/modules/learning/knowledge_base/all_knowledge_base.jsonl
        │  （seed_knowledge.py · 启动时读取本地 knowledge_base/all_knowledge_base.jsonl 并 hash 幂等重灌）
        ▼
SQLite 四张结构化表：knowledge_card / qa_pair / rag_chunk / b_layer_insight
        │  （knowledge.py 从数据库查询 + 渲染 + 检索）
        ▼
/recommend  /chat
```

- **JSONL 单源维护**：`.../knowledge_base/all_knowledge_base.jsonl`（710 条），改它+重启即重灌
- **记录类型**：`knowledge_card` 知识卡片(289) / `qa_pair` 问答对(205) / `rag_chunk` RAG 切块(167) / `b_layer_insight` 通俗话术(49)
- **四张表**：字段完整建模 + `raw_json` 存原始完整记录，保证全量无损
- **知识来源分层**：
  - A-教材骨架：6 本权威教材精读（个人理财 / Investments / 货币金融学 / 金融市场基础知识 / 证券投资基金 / 西方经济学）
  - B-通俗读物：5 本通俗书的话术、比喻、误区
  - C-官方投教：证监会、上交所、人民银行的权威口径兜底

### 接口

| 接口 | 路径 | 说明 |
|------|------|------|
| 获取推荐 | `GET /api/v1/learning/recommend?count=3&theme={可选}` | 从知识卡片采样 |
| 关键词学习 | `POST /api/v1/learning/chat` `{"message":"复利"}` | 检索卡片+问答对，返回结构化讲解 |
| 学习视频 | `GET /api/v1/learning/videos?level=&topic=&keyword=` | B 站金融视频，按阶段/主题筛选（51 个） |
| 视频推荐 | `GET /api/v1/learning/videos/recommend?level=L1&count=6` | 按阶段随机推荐视频 |
| 抽题 | `GET /api/v1/assessment/question?difficulty=L2&exclude=id1,id2` | 按难度抽一道选择题（不含答案），桶空就近回退 |
| 判题 | `POST /api/v1/assessment/grade` `{"id":"...","answer":"A"}` | 判分，返回正确字母与解析 |
| 进阶文章 | `GET /api/v1/advanced/posts` | （旧）博主文章列表，当前前端未使用 |
| 模拟案例 | `GET /api/v1/simulation/cases` `/answer` | 历史案例 |
| 决策分析 | `POST /api/v1/decision/analyze` | 个股分析（模拟数据） |
| 智能对话 | `POST /api/v1/chat/advice` `/advice/stream` | DeepSeek 大模型 |

**知识库格式**（`knowledge_card` 示例关键字段）：

```json
{
  "type": "knowledge_card",
  "id": "GRLC-ch1-01",
  "title": "什么是个人理财规划",
  "plain_definition": "通俗定义…",
  "example": "例子…",
  "detail": "教材原文…",
  "common_misconception": "常见误区…",
  "quiz": {"question": "…", "answer": "…"},
  "theory_source": "《个人理财》第6版",
  "difficulty": "L1"
}
```

> **版权说明**：知识库原始 PDF 存放在 `知识库书籍/`（**已被 `.gitignore` 忽略，不入库**），仅限内部/答辩演示使用。仓库里只提交已加工成 JSONL 的内容。

---

## 六、用户定级系统

首次访问没有等级时，前端弹出一个 `@st.dialog` 定级弹窗；后端是**无状态**的，只负责「抽一道题」和「判一道题」，自适应流程全部由前端驱动。

- **题库**：直接从知识库 `knowledge_card` 的 `quiz` 字段解析出规范选择题（题干含 ≥3 个 A/B/C/D 选项、答案以字母开头），共 **82 道**，按难度分桶：L1(36) / L1.5(2) / L2(29) / L2.5(10) / L3(5)，进程内 `lru_cache` 缓存，重启即重载。
- **自适应算法**：从 L2 起步，答对难度 +0.5、答错 −0.5；L3 连对 2 题触顶、L1 连错 2 题触底。至少答 5 题才允许提前终止，最多 8 题，避免少量题目过早定级。
- **就近回退**：指定难度桶抽完时，后端按 ±0.5 / ±1.0 / ±1.5 档自动回退相邻难度；`exclude` 参数传本次已出过的题 id，避免重题。
- **等级持久化**：结果同时写入 URL query param（`?ul=L2`，Python 端单一可信源，立即生效）和浏览器 `localStorage`（跨标签/重开浏览器保持），刷新或外链分享都不丢；「重新测试」会一并清除。
- **消费方**：基础认知页显示当前等级，进阶视频页按等级默认预选视频。

| 等级 | 名称 | 定位 |
|------|------|------|
| L1 | 零基础 | 预算、储蓄、复利等基础概念 |
| L1.5 | 入门预备 | 可开始接触基金、债券等入门产品 |
| L2 | 入门 | 系统学习资产配置与基金选择 |
| L2.5 | 进阶预备 | 组合理论、估值、宏观政策 |
| L3 | 进阶 | 衍生品、期权策略、货币政策传导 |

---

## 七、常见问题排查

| 现象 | 原因 | 解决 |
|------|------|------|
| 前端打不开 / 后端接口 500 或空响应 | **后端没起来**（8000 未监听） | 检查 `pkill -f "uvicorn backend.app"` 后，用 `uv run python main.py` 重启；确认 venv 已装 uvicorn |
| `Expecting value: line 1 column 1` | 前端拿到空响应 → 后端进程 down 或旧进程占用端口 | 重启后端；见上 |
| 模块1 `/recommend` 无内容 | 数据库没内容 | 重启后端，seed_knowledge 会按 hash 自动重灌知识库 |
| Streamlit 起不来 | venv 缺 streamlit | `uv pip install streamlit` |
| 智能对话不可用 | 未配置 DeepSeek key | 在 `.env` 填 `DEEPSEEK_API_KEY` |
| 定级测试题目加载/提交失败 | 后端没起来或网络抖动 | 弹窗内点「重试」；仍失败则重启后端（题库从 JSONL 解析，无需建表） |
| 想重置等级 / 换个起点 | 已记录的等级想重测 | 侧边栏「重新测试」会清掉 `?ul=` 与 localStorage 后重弹 |

### 常用命令

```bash
# 启动
uv run python main.py

# 只看日志
tail -f /tmp/finaca_main.log

# 停止服务
pkill -f "uvicorn backend.app"; pkill -f "streamlit run"

# 单独起后端（调试）
uv run uvicorn backend.app:app --port 8000 --reload
```

---

## 八、Roadmap（规划中）

- [ ] `/recommend` 升级：结合用户定级做按难度/主题的智能动态推荐（替代随机采样）
- [ ] `/chat` 接入 RAG + DeepSeek 做深度指导（WebChat 概念，对应 `rag_chunk`）
- [ ] 前端接上 3、4 模块已实现的接口
- [ ] 模拟判断 / 决策辅助接入 AkShare / BaoStock 实时行情
- [ ] 定级题库扩充：当前 L1.5/L3 题量偏少，补充规范选择题