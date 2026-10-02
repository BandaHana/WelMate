# WelMate 财伴

成长陪伴式个人理财学习助手。本轮交付为本地 MVP：FastAPI + Streamlit + SQLite，四个功能页面均已接入。

| 功能 | 当前能力 |
|---|---|
| 用户定级 | 82 道选择题；自适应难度；至少 5 题、最多 8 题；实际抽题难度参与评分 |
| 基础认知 | 710 条知识库入库；按等级/主题推荐；已学与已展示内容降权；保存学习记录 |
| 进阶学习 | 51 个 B 站视频，按等级/主题/关键词筛选 |
| AI 问答 | 中文/英文关键词检索增强；最近 12 条上下文；来源展示；SSE 流式；模型失败展示知识库内容 |
| 模拟判断 | 3 个风险练习；作答后显示答案；幂等计分；持久化个人历史 |
| 决策辅助 | 研报文本提取及原文依据；录入/JSON 导入指标核对；模拟持仓保存、查看、移除 |

## 快速启动

```bash
uv sync --frozen
cp .env.example .env
uv run python main.py --check
uv run python main.py
```

默认前端：http://127.0.0.1:8501；API 文档：http://127.0.0.1:8000/docs；健康检查：http://127.0.0.1:8000/health。

启动入口先检查配置、依赖和端口，等待后端就绪后启动前端；任一进程退出会清理另一个进程。Ctrl+C 停止。`DEV_RELOAD=true` 可开启后端开发热重载，修改后端代码后默认需重启服务。

`.env.example` 包含端口、模型和数据库设置。前端统一使用 `API_BASE_URL`；未配置时根据 `API_PORT` 连接本机后端。数据库默认位于项目根目录 `finaca.db`，不受启动工作目录影响。

AI Key 可在 `.env` 配置 `DEEPSEEK_API_KEY`，或在页面本次输入。Key 不写入数据库。缺少 Key 时仍可学习、练习、解析研报及核对指标。

默认模型 `deepseek-flash`，推理参数依据 [DeepSeek 官方接口说明](https://api-docs.deepseek.com/)及[思考模式说明](https://api-docs.deepseek.com/guides/thinking_mode/)配置，可用环境变量覆盖。

## 项目结构

```text
main.py                        一键启动与进程管理
backend/
  app.py                       路由、启动建表、知识库就绪检查
  config.py / database.py       后端配置及数据库连接
  identity.py / models.py       匿名学习标识及知识/进度/练习/持仓模型
  seed_knowledge.py             JSONL 哈希同步，只替换知识库表
  services/
    llm.py                     模型传输与错误处理
    retrieval.py               本地知识检索、来源及上下文
  modules/
    assessment/                抽题和判分
    learning/                  推荐、关键词学习、视频、学习记录
    chat/                      知识库增强问答及 SSE
    simulation/                风险练习与历史
    decision/                  原文提取、指标核对、模拟持仓
    advanced/                  已弃用的演示博文接口，保留兼容
frontend/
  app.py                       页面注册和定级编排
  config.py / api_client.py    统一连接和浏览器标识
  assessment.py               独立于 UI 的定级状态转换
  browser_state/              localStorage 桥接组件
  components.py / views/       公共组件与四个页面
tests/                         单元、API 和 Streamlit 交互检查
Dockerfile / compose.yaml      本地容器运行准备
.github/workflows/checks.yml   回归检查及容器构建/健康检查
PLAN.md                        阶段完成与验证记录
```

## 数据与身份

知识库源：`backend/modules/learning/knowledge_base/all_knowledge_base.jsonl`，包含知识卡片 289、问答对 205、RAG 切块 167、通俗话术 49 条。源文件变化后重启会同步知识表，学习记录、练习和持仓表保留。知识库原始书籍 PDF 不提交仓库。

定级结果保存在浏览器和 `?ul=` 参数中。匿名学习标识由浏览器生成并持久化，API 使用 `X-Learner-Id` UUID 请求头隔离记录。清除浏览器站点数据会生成新标识，原记录仍在数据库中，但新标识无法访问。复制 URL 只带等级，不带学习标识。

这套标识适用于本地演示，不是账号鉴权；所有服务默认只对本机开放。公开上线前需要账号登录、授权校验、HTTPS、请求限制及数据库迁移管理。目前新增表由启动建表创建，尚未引入通用 schema 迁移框架。

## 主要接口

| 方法/路径（均以 `/api/v1` 开头） | 说明 |
|---|---|
| GET `/assessment/question?difficulty=L2&exclude=...` | 隐藏答案，完整邻近难度回退 |
| POST `/assessment/grade` | `{id, answer}` 判题 |
| GET `/learning/recommend?level=L2&theme=...&exclude=...` | 带学习标识的分级推荐 |
| GET `/learning/themes`、`/learning/videos` | 主题及视频资源 |
| POST `/learning/chat` | `{message}` 返回最优命中的知识卡片/问答对 |
| GET `/learning/progress`、PUT `/learning/progress/{card_id}` | 带学习标识的学习记录 |
| POST `/chat/advice`、`/chat/advice/stream` | 问答；`message/level/history/model/api_key/reasoning_effort` |
| GET `/simulation/cases`、`/simulation/cases/{id}` | 作答前不返回答案与解析 |
| POST `/simulation/answer` | 带学习标识；`{case_id, choice, attempt_id}`；重试复用 UUID |
| GET `/simulation/history` | 带学习标识的个人历史 |
| POST `/decision/analyze-report` | `{content, source, symbol?}` 解析文本 |
| POST `/decision/analyze` | 核对用户录入指标 |
| PUT/GET/DELETE `/decision/portfolio[/symbol]` | 带学习标识的模拟持仓 |

SSE 事件依次包含 `sources`、一个或多个 `delta`、可选 `error` 和 `done`，每个 `data` 为 JSON。后端对模型异常使用通用提示，不向页面返回异常中的凭据或内部连接信息。

指标导入 JSON 示例（教学假设，不代表真实证券）：

```json
{
  "symbol": "DEMO",
  "name": "教学示例",
  "source": "教学假设",
  "as_of": "2026-10-02",
  "price": 10,
  "pe": 15,
  "industry_pe": 20,
  "roe": 12,
  "debt_ratio": 40,
  "shares": 100
}
```

研报支持粘贴文本或上传 UTF-8 `.txt/.md`，20–50000 字；当前为原文句子提取和关键词归类，展示字符位置供核对，未实现 PDF/OCR 或大模型深度研报分析。指标分析使用用户数据，显示来源、日期和缺失字段；持仓名义金额按录入价格计算，不是实时市值。实时行情、真实交易和付费权限未接入。

## 验证与容器

```bash
uv run --no-sync python -m unittest discover -v
uv run --no-sync python -m compileall -q backend frontend main.py
```

测试使用临时 SQLite；模型调用被模拟，不需要 Key。UI 检查覆盖四个页面以及模拟作答、研报提交。真实 Key、容器和浏览器验证的情况见 `PLAN.md`。

装有 Docker 的环境可运行：

```bash
docker compose config --quiet
docker compose up --build -d --wait
docker compose logs -f
# 停止容器，保留数据库卷
docker compose down
```

容器 API 使用 `/data/finaca.db`，数据库保存在 `welmate-data` 命名卷。UI 通过内部服务名连接 API；宿主机端口绑定 `127.0.0.1`。`.env` 和本地数据库不进入镜像。CI 配置将在你 push 后触发；本轮没有 push 或正式上线。

## 后续扩展

- 扩充 L1.5（2 题）和 L3（5 题）题库，并评估定级质量。
- 为检索建立固定问题集、量化召回率，再考虑语义检索。
- 接入有来源及时间戳的行情服务。
- 正式 SaaS 的账号、鉴权、数据库迁移及部署方案。
