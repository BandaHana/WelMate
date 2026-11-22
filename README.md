# WelMate 财伴

本地理财学习助手，使用 FastAPI、Streamlit 和 SQLite。二期核心软件功能已按优先级补齐；真实外部接口、全量资料审校及真人试用仍待验收，详见 [二期记录](PHASE2.md)。

| 功能 | 当前能力 |
|---|---|
| 用户定级 | 102 道题，5–8 题自适应测评；L1.5 为 12 题、L3 为 15 题 |
| 基础认知 | 710 条知识记录；分级/主题推荐、已学记录、最近案例薄弱主题优先；同义词检索及未命中学习入口 |
| AI 问答 | DeepSeek、智谱 GLM、Kimi、通义千问；本地检索、来源展示、最近 12 条上下文、流式输出及本地兜底 |
| 进阶学习 | 51 条视频索引；主题/等级筛选，完成、收藏、稍后再学；视频资料核验待完成 |
| 模拟判断 | 10 个历史资料案例 + 1 个算术教学情境；判断/事实/依据三项评分，历史快照、最近十次复习入口 |
| 决策辅助 | Tushare 有日期的 A 股日线/指标/公告查询，本地缓存和关注记录；研报原文数字定位及手工指标核对 |

知识、视频和案例共用八类学习主题，页面可相互跳转。正式流程使用关注列表；旧版模拟持仓仅保留兼容接口和数据。

## 快速启动

```bash
uv sync --frozen
cp .env.example .env
uv run python main.py --check
uv run python main.py
```

前端：http://127.0.0.1:8501；API 文档：http://127.0.0.1:8000/docs；健康检查：http://127.0.0.1:8000/health。

启动入口检查配置、依赖和端口，等待后端就绪后启动前端；任一进程退出会清理另一个进程。Ctrl+C 停止。默认后端修改后需重启，`DEV_RELOAD=true` 可开启开发重载。

`.env.example` 包含端口、模型和数据库设置。前端使用 `API_BASE_URL`，未配置时按 `API_PORT` 连接本机。SQLite 默认位于项目根目录 `finaca.db`。

可选外部服务配置：

- AI 问答可在「基础理财认知」打开。先选服务商，再选模型。切换时页面会提示确认 API Key 的模型访问权限。各服务商的会话和页面输入的 Key 在当前会话内独立保留，同一家已授权的模型可共用 Key。也可以在本地 `.env` 配置。发送问题后先检索本地知识库，再由所选模型流式回答。检索有结果时展示来源，未命中时由模型按通用理财知识回答。缺少有效 Key 或模型调用失败时，仍可查看匹配到的本地资料。
- `TUSHARE_TOKEN`：在本地 `.env` 填写已有 Token，并确认对应接口权限。日线、估值、公告等可能有不同权限，详见 [数据来源](docs/DATA_SOURCES.md)。真实成功调用尚未验收。

| 服务商 | Key 环境变量 | 默认模型 | 可选覆盖 |
|---|---|---|---|
| [DeepSeek](https://api-docs.deepseek.com/) | `DEEPSEEK_API_KEY` | `deepseek-flash` | `DEFAULT_MODEL`、`DEEPSEEK_BASE_URL` |
| [智谱 GLM](https://docs.bigmodel.cn/cn/guide/models/vlm/glm-5.3-flash) | `ZHIPU_API_KEY` | `glm-5.3-flash` | `ZHIPU_MODEL`、`ZHIPU_BASE_URL` |
| [Kimi](https://platform.kimi.com/docs/get-api-key) | `MOONSHOT_API_KEY` | `kimi-k3.1-pro` | `MOONSHOT_MODEL`、`MOONSHOT_BASE_URL` |
| [通义千问 Qwen](https://help.aliyun.com/zh/model-studio/compatibility-of-openai-with-dashscope) | `DASHSCOPE_API_KEY` | `qwen-plus` | `DASHSCOPE_MODEL`、`DASHSCOPE_BASE_URL` |

服务商卡片使用本地 Logo 识别各平台。素材版权归各品牌所有。[DeepSeek 品牌素材](https://github.com/deepseek-ai/awesome-deepseek-integration/tree/main/docs/_logo%20svg) · [智谱官网图标](https://z-cdn.chatglm.cn/z-ai/static/logo.svg) · [Kimi 品牌素材](https://github.com/MoonshotAI/Branding-Guide) · [通义千问图标](https://github.com/Tongyi-MAI/Qwen-UI-Agent/blob/main/public/brand-logos/qwen.svg)

Qwen 默认使用百炼北京地域的兼容地址，其他地域需配置与 Key 匹配的 `DASHSCOPE_BASE_URL`。Kimi 将历史对话作为本轮的文本上下文，以兼容 K3 系列的原生历史消息格式要求。[阿里云地址说明](https://help.aliyun.com/zh/model-studio/base-url) · [Kimi Chat Completions 说明](https://platform.kimi.com/docs/api/chat)

缺少 Key/Token 时，定级、知识、案例、视频索引、研报文本解析、手工指标核对和关注列表仍可使用。视频播放和外部数据查询需要联网。

## 数据及持久化

知识源 `backend/modules/learning/knowledge_base/all_knowledge_base.jsonl` 含 289 张卡片、205 对问答、167 个 RAG 切块及 49 条通俗话术。启动按源文件哈希同步知识表；个人学习、视频状态、关注、案例作答和反馈快照保留。原始书籍 PDF 不提交仓库。本轮校正五张卡片的部分内容，全库内容审校尚未完成。

定级保存在浏览器及 `?ul=` 参数。浏览器生成持久化 UUID，API 通过 `X-Learner-Id` 隔离本地记录。清除站点数据会生成新标识，旧记录仍在数据库中；复制 URL 只携带等级。这是本地匿名学习机制，不是账号鉴权。默认服务仅监听本机。

新增表由启动自动建表创建；旧数据不删除，通用 schema 迁移框架尚未引入。备份时停止服务并复制 SQLite 文件。公开 SaaS 的登录、授权、HTTPS 和部署属于后续范围。

## 数据展示边界

股票页展示**所标交易日期的未复权日线收盘资料**，不表示盘中实时价格。只在用户主动查询/刷新时访问服务商；行情缓存十五分钟，强制刷新也至少间隔一分钟。停牌、休市、字段权限不足、限流或断网时，显示明确提示；如存在不超过三十天的缓存，标明旧缓存及数据日期。没有可核验价格时不编造数字，也不生成价格分析。

关注列表保存标的和查看记录，不计算持仓收益。公司公告来自可选的公告索引接口，保留标题、披露日期和原文链接；权限不足时说明原因。没有接入通用新闻聚合或实时交易。

研报支持粘贴文本或上传 UTF-8 `.txt/.md`，20–50000 字。本地提取句子和最多 100 个数字、单位、字符位置及上下文；不推断财务口径，不验证报告真伪。PDF/OCR 和大模型深度研报分析未实现。指标录入/JSON 导入须提供来源与日期；缺失字段明确显示。

案例题面只提供判断时点资料，提交三项选择后才显示后续信息。按规则评分 4/3/3，总分 10；题面选择考查风险和条件，不按事后涨跌给交易决策定对错。每次提交保存当时题干、所选内容、参考选项、来源及反馈快照，历史回看可对照复盘；资料修订不改变过去的反馈。旧版记录未保存的选项文字不会补猜。案例官方来源日期已核对，团队交叉审校待完成。

视频标题/作者/时长/摘要主要来自原索引。`scripts/audit_videos.py` 可核查公开元数据；当前平台接口无法访问，51 条均未完成核验，页面会显示状态。元数据匹配也不能替代人工观看与主题/摘要审校。

## 主要接口

均以 `/api/v1` 开头；个人记录接口需要 `X-Learner-Id`。

| 方法/路径 | 说明 |
|---|---|
| GET `/assessment/question?difficulty=L2&exclude=...`，POST `/assessment/grade` | 隐藏答案的抽题、`{id, answer}` 判分 |
| GET `/learning/recommend`、`/learning/themes`、`/learning/related` | 分级、主题及相关知识推荐 |
| GET `/learning/search?keyword=...`，POST `/learning/chat` | 多结果及建议、单条知识查询 |
| GET `/learning/progress`，PUT `/learning/progress/{card_id}` | 知识学习记录 |
| GET `/learning/videos`、`/learning/videos/progress` | 视频索引及个人状态 |
| PUT `/learning/videos/{bvid}/progress` | 可独立更新 `{completed?, favorite?, later?}` |
| GET `/chat/providers` | 服务商、默认模型、可选模型列表及各模型的推理程度选项 |
| POST `/chat/advice`、`/chat/advice/stream` | 问答：`message` 与可选 `provider/level/history/model/api_key/reasoning_effort`。`provider` 默认为 `deepseek` |
| GET `/simulation/cases`、`/simulation/cases/{id}` | 题面及主题/难度筛选 |
| POST `/simulation/answer` | `{case_id, choice, fact_choice, reason_choice, attempt_id}`，重试复用 UUID |
| GET `/simulation/history`、`/simulation/attempts/{uuid}` | 最近复习主题及已存反馈 |
| GET `/decision/stocks/search?keyword=...`、`/decision/stocks/{symbol}` | 名称/代码及日线资料；支持 `?refresh=true` |
| GET `/decision/stocks/{symbol}/announcements` | 带日期的公司公告索引 |
| GET `/decision/watchlist`，PUT/DELETE `/decision/watchlist/{symbol}` | 关注/查看历史，保存时传 `{name}` |
| POST `/decision/analyze-report`、`/decision/analyze` | `{content, source, symbol?}` 文本解析、用户指标核对 |

旧 `/decision/portfolio` 接口已标记弃用。SSE 事件包括 `sources`、`delta`、可选 `error` 及 `done`；内容均为 JSON，异常提示不返回凭据。

## 项目结构

```text
main.py                       本地启动、检查、进程管理
backend/app.py                路由、建表及资料就绪
backend/models.py             知识、记录、案例、行情缓存模型
backend/seed_knowledge.py      知识库哈希同步
backend/services/             模型传输与共享词法检索
backend/modules/assessment/   原题库及新增教学题
backend/modules/learning/     知识、推荐、统一主题、视频
backend/modules/chat/         有来源的问答及流式输出
backend/modules/simulation/   案例、资料截止日期及评分
backend/modules/decision/     研报、指标、行情、关注列表
frontend/                     页面、匿名标识、定级与跳转
scripts/audit_videos.py        视频公开元数据核查工具
tests/                        临时数据库单元/API/UI 回归
docs/                         来源、验收与演示步骤
Dockerfile / compose.yaml     本地容器准备
.github/workflows/checks.yml  回归及容器构建/健康检查
PLAN.md / PHASE2.md            MVP 历史与二期进度
```

## 验证与容器

```bash
uv run --no-sync python -m unittest discover -v
uv run --no-sync python -m compileall -q backend frontend scripts main.py
```

测试使用临时 SQLite 和模拟外部服务，覆盖用户隔离、重启持久化、作答幂等与快照、数据降级和页面操作。真实服务与人工验收要求见 [本地验收](docs/LOCAL_ACCEPTANCE.md)，演示流程见 [演示脚本](docs/DEMO.md)。

装有 Docker 时可运行：

```bash
docker compose config --quiet
docker compose up --build -d --wait
docker compose logs -f
docker compose down
```

数据库卷 `welmate-data` 持久化 `/data/finaca.db`；宿主机端口绑定本机，`.env` 与本地数据库不进入镜像。本机没有 Docker，构建及运行待验收；CI 在用户 push 后触发。本轮不 push、不上线。
