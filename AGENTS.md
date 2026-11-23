# WelMate 项目协作指南

WelMate 财伴是本地理财学习助手。后端使用 FastAPI、SQLAlchemy 和 SQLite，前端使用 Streamlit，页面与用户提示以中文为主。

## 启动与验证

在仓库根目录运行。开发环境和 CI 使用 Python 3.13，依赖由 `uv` 和 `uv.lock` 管理。

```bash
uv sync --frozen
uv run python main.py --check
uv run python main.py
```

默认前端为 `http://127.0.0.1:8501`，后端健康检查为 `http://127.0.0.1:8000/health`，接口文档为 `http://127.0.0.1:8000/docs`。`main.py` 等待后端就绪后启动前端，按 Ctrl+C 可停止两者。需要覆盖配置时，从 `.env.example` 创建本地 `.env`。DeepSeek 和 Tushare 的凭据可选，保留无凭据时的本地学习与降级流程。

```bash
uv run --no-sync python -m unittest discover -v
uv run --no-sync python -m compileall -q backend frontend scripts main.py
git diff --check
```

可用 `uv run --no-sync python -m unittest -v tests.test_simulation` 单跑相关模块。API/UI 测试用临时 SQLite、FastAPI `TestClient` 和 Streamlit `AppTest`，外部服务用 mock。变更容器配置时，对照 `.github/workflows/checks.yml` 验证 `docker compose config --quiet`、`docker compose up --build -d --wait` 及两项健康检查。

## 代码入口

| 路径 | 职责 |
| --- | --- |
| `main.py`、`backend/app.py` | 本地进程管理、FastAPI 启动生命周期、`/api/v1` 路由与 `/health` |
| `backend/database.py`、`backend/models.py`、`backend/seed_knowledge.py` | 数据库会话、模型和知识库同步 |
| `backend/modules/assessment/`、`frontend/assessment.py` | 抽题、判分与前端定级流程 |
| `backend/modules/learning/`、`backend/modules/learning/topics.py` | 知识检索、推荐、学习进度、视频和跨模块主题 |
| `backend/modules/chat/`、`backend/services/` | 问答接口、共享检索、模型调用与流式降级 |
| `backend/modules/simulation/`、`backend/modules/decision/` | 案例题与评分、行情与关注列表、研报证据与指标核对 |
| `frontend/app.py`、`frontend/views/` | 页面入口与导航，按顺序包含基础认知、进阶学习、模拟判断、决策辅助 |
| `frontend/api_client.py`、`frontend/browser_state/` | 前端 API 请求、匿名学习标识与浏览器状态 |

## 修改时保留的行为

- 变更 API 时同步核对前端调用和响应字段。前端通过 `frontend/config.py` 的 `api_url()` 构造地址，个人记录请求复用 `frontend/api_client.py`。后端通过 `backend/identity.py` 验证 `X-Learner-Id` 为 UUID，并按该标识隔离读写。它用于本地匿名学习记录，公开部署需要独立的鉴权。URL 的 `?ul=` 只携带学习等级。
- 知识内容在 `backend/modules/learning/knowledge_base/all_knowledge_base.jsonl` 维护。启动按文件哈希更新知识表，保留个人记录。修改知识条目和视频时保留稳定 ID，主题复用 `learning/topics.py`。视频审计脚本 `scripts/audit_videos.py` 会联网并更新 `backend/modules/learning/data/video_audit.json`。
- SQLite 默认位于项目根目录的 `finaca.db`。当前启动时用 `create_all()` 创建缺失表。调整已有表结构时，考虑旧数据库的升级路径并保留学习记录。提交时排除 `.env`、本地数据库和原始书籍 PDF。
- 定级题和案例在提交前隐藏答案。历史案例的题面资料须在判断日期当天或之前公开，后续资料在提交后展示。作答重试复用 `attempt_id`，历史复盘从已保存的反馈快照读取。旧记录缺少的选项与反馈应明确提示。
- 问答保留知识来源、本地兜底和 SSE 事件 `sources`、`delta`、可选 `error`、`done`。外部服务错误提示隐藏凭据。行情展示 Tushare 未复权日线收盘数据，标注交易日期、来源和缓存状态。缺少可信价格时显示缺失，研报提取保留原文位置和上下文。
- 进阶视频使用 `/api/v1/learning/videos`，决策页使用 `/api/v1/decision/watchlist`。`/api/v1/advanced` 和 `/api/v1/decision/portfolio` 已弃用，改动相关代码时保留现有兼容性。
