# WelMate 财伴

本地理财学习助手，使用 FastAPI、Streamlit 和 SQLite。可以从定级测评开始，阅读知识卡片、观看进阶视频、练习案例判断，并查阅行情与研报资料。

| 功能 | 用法 |
|---|---|
| 用户定级 | 通过自适应测评获得 L1 至 L3 的学习等级 |
| 基础认知 | 按主题和等级查看推荐，用关键词或常见别名搜索知识卡片，沿前后节学习并回看已学记录 |
| AI 问答 | 在固定对话区向 DeepSeek、智谱 GLM、Kimi 或通义千问提问，查看流式回答和资料来源 |
| 进阶学习 | 按主题、等级和关键词筛选视频，收藏或标记为稍后再学、已完成 |
| 模拟判断 | 根据历史资料或教学情境作答，查看判断、事实和依据三项评分，回看作答时的资料和反馈 |
| 决策辅助 | 查询 A 股日线收盘资料和公告，管理关注列表，定位研报原文中的数字并核对手工指标 |

知识、视频和案例共用八类主题，可以从同一主题继续阅读、看视频或做案例。

## 快速启动

### 桌面启动器

Windows 运行 `py launcher.py`，Linux 运行 `python3 launcher.py`。需要带 Tkinter 的 Python。启动器使用已安装的 `uv` 同步锁定依赖，也可以直接使用已准备好的项目虚拟环境。

在窗口中点击「启动」，等状态变为运行中后点击「打开财伴」。「关闭服务」会停止该窗口启动的前后端，退出窗口也会停止它们。桌面启动使用单进程后端和固定的项目端口配置。

可填写 DeepSeek、智谱 GLM、Kimi、通义千问或 Tushare 的密钥，再点击「保存到本机」。Windows 保存在 `%LOCALAPPDATA%\WelMate\api-keys.json`，Linux 保存在 `$XDG_CONFIG_HOME/WelMate/api-keys.json`（默认 `~/.config/WelMate/api-keys.json`）。这是本机用户目录中的明文文件，保存过程不联网。留空并保存可从桌面配置中移除对应密钥。已保存的非空值在下次桌面启动时优先于现有环境和 `.env`。用户调用在线问答或行情时，WelMate 会向所选服务商提交认证所需的密钥。

### 终端启动

macOS 和 Linux 也可在安装 `uv` 后用以下命令管理后台服务。

```bash
./start.sh
./stop.sh
```

启动会按锁文件同步依赖，等前后端就绪后显示地址。关闭只作用于当前项目目录中由 `start.sh` 启动的实例。运行日志在 `.welmate/welmate.log`。

需要在终端查看实时日志时，可前台启动。

```bash
uv sync --frozen
uv run python main.py --check
uv run python main.py
```

启动后可打开 [前端](http://127.0.0.1:8501)、[API 文档](http://127.0.0.1:8000/docs) 和 [健康检查](http://127.0.0.1:8000/health)。

`main.py` 检查配置、依赖和端口，等后端就绪后再启动前端。按 `Ctrl+C` 停止服务。设置 `DEV_RELOAD=true` 可开启后端开发重载。

需要修改默认配置时，可将 `.env.example` 复制为 `.env`，再设置端口、模型和数据库。前端默认按 `API_PORT` 连接本机后端，也可以用 `API_BASE_URL` 指定地址。SQLite 默认使用项目根目录的 `finaca.db`。

## 外部服务

在「基础理财认知」打开「AI 智能问答」，选择服务商和模型。API Key 可以在页面输入，也可以配置在 `.env` 中。各服务商独立保留当前会话的对话和 Key。

问答先查本地知识库，再将问题、最近 12 条对话消息和匹配资料交给所选模型流式回答。命中时展示资料来源。未命中时，模型按通用理财知识回答。模型不可用时，页面展示已匹配的本地资料或连接提示。

| 服务商 | Key 环境变量 | 默认模型 | 可选覆盖 |
|---|---|---|---|
| [DeepSeek](https://api-docs.deepseek.com/) | `DEEPSEEK_API_KEY` | `deepseek-flash` | `DEFAULT_MODEL`、`DEEPSEEK_BASE_URL` |
| [智谱 GLM](https://docs.bigmodel.cn/cn/guide/models/vlm/glm-5.3-flash) | `ZHIPU_API_KEY` | `glm-5.3-flash` | `ZHIPU_MODEL`、`ZHIPU_BASE_URL` |
| [Kimi](https://platform.kimi.com/docs/get-api-key) | `MOONSHOT_API_KEY` | `kimi-k3.1-pro` | `MOONSHOT_MODEL`、`MOONSHOT_BASE_URL` |
| [通义千问 Qwen](https://help.aliyun.com/zh/model-studio/compatibility-of-openai-with-dashscope) | `DASHSCOPE_API_KEY` | `qwen-plus` | `DASHSCOPE_MODEL`、`DASHSCOPE_BASE_URL` |

服务商卡片使用随项目加载的品牌标志。[DeepSeek 品牌素材](https://github.com/deepseek-ai/awesome-deepseek-integration/tree/main/docs/_logo%20svg) · [智谱官网图标](https://z-cdn.chatglm.cn/z-ai/static/logo.svg) · [Kimi 品牌素材](https://github.com/MoonshotAI/Branding-Guide) · [通义千问图标](https://github.com/Tongyi-MAI/Qwen-UI-Agent/blob/main/public/brand-logos/qwen.svg)

Qwen 默认连接百炼北京地域。使用其他地域的 Key 时，将 `DASHSCOPE_BASE_URL` 设为对应地址。Kimi 以文本上下文传递历史对话。[阿里云地址说明](https://help.aliyun.com/zh/model-studio/base-url) · [Kimi Chat Completions 说明](https://platform.kimi.com/docs/api/chat)

在 `.env` 中设置 `TUSHARE_TOKEN` 即可连接行情服务。日线、估值和公告分别使用对应的接口权限。

## 数据及持久化

知识库源文件为 `backend/modules/learning/knowledge_base/all_knowledge_base.jsonl`。启动时根据文件哈希同步知识表，并保留学习进度、视频状态、关注列表和案例作答记录。

浏览器保存学习等级和匿名学习标识。API 通过 `X-Learner-Id` 区分学习记录，链接中的 `?ul=` 用于传递学习等级。清除站点数据后，浏览器会生成新的学习标识，原记录留在数据库中。

启动时会创建缺失的数据库表。备份时，先停止服务，再复制 SQLite 文件。

## 资料展示

- **行情与公告**展示标注交易日期的未复权日线收盘资料、数据来源和缓存状态。行情缓存十五分钟，强制刷新间隔至少一分钟。查询异常时显示状态，若有三十天内的旧缓存则标明缓存日期。公告列表保留标题、披露日期和原文链接。
- **关注列表**保存标的和查看记录，可以在列表内打开日线资料，并将数据带入指标核对表单。
- **研报解析**支持粘贴文本或上传 UTF-8 `.txt`、`.md` 文件，接收 20 至 50,000 字。页面列出提取的数字、单位和原文位置。指标核对支持手工录入和 JSON 导入，两种方式都填写数据来源和日期。
- **案例判断**在提交前显示判断时点可取得的资料，提交后展示结果、参考选项和评分依据。三项分值依次为 4、3、3 分。复盘读取作答时保存的题干、选项、来源和反馈。
- **进阶视频**显示标题、作者、时长、摘要和核验状态。`scripts/audit_videos.py` 用于核查公开元数据。


## 主要接口

接口前缀为 `/api/v1`。调用个人记录接口时传入 `X-Learner-Id`。

| 方法/路径 | 说明 |
|---|---|
| GET `/assessment/question?difficulty=L2&exclude=...`，POST `/assessment/grade` | 隐藏答案的抽题、`{id, answer}` 判分 |
| GET `/learning/recommend`、`/learning/themes`、`/learning/related` | 分级、主题及相关知识推荐 |
| GET `/learning/search?keyword=...`，POST `/learning/chat` | 多结果及建议、单条知识查询 |
| GET `/learning/cards/{card_id}` | 按 ID 查询知识卡片及前后节 |
| GET `/learning/progress`，PUT `/learning/progress/{card_id}` | 知识学习记录 |
| GET `/learning/videos`、`/learning/videos/progress` | 视频索引及个人状态 |
| PUT `/learning/videos/{bvid}/progress` | 可独立更新 `{completed?, favorite?, later?}` |
| GET `/chat/providers` | 服务商、默认模型、可选模型列表及各模型的推理程度选项 |
| POST `/chat/advice`、`/chat/advice/stream` | 问答请求包含 `message`，可选 `provider`、`level`、`history`、`model`、`api_key`、`reasoning_effort`。默认服务商为 `deepseek` |
| GET `/simulation/cases`、`/simulation/cases/{id}` | 题面及主题/难度筛选 |
| POST `/simulation/answer` | `{case_id, choice, fact_choice, reason_choice, attempt_id}`，重试复用 UUID |
| GET `/simulation/history`、`/simulation/attempts/{uuid}` | 最近复习主题及已存反馈 |
| GET `/decision/stocks/search?keyword=...`、`/decision/stocks/{symbol}` | 名称/代码及日线资料；支持 `?refresh=true` |
| GET `/decision/stocks/{symbol}/announcements` | 带日期的公司公告索引 |
| GET `/decision/watchlist`，PUT/DELETE `/decision/watchlist/{symbol}` | 关注列表和查看记录，保存时传 `{name}` |
| POST `/decision/analyze-report`、`/decision/analyze` | `{content, source, symbol?}` 文本解析、用户指标核对 |

流式问答通过 SSE 发送 `sources`、`delta`、可选的 `error` 和 `done`，事件内容为 JSON。旧版 `/decision/portfolio` 接口标记为弃用。

## 项目结构

```text
launcher.py                   图形界面启停、本地密钥配置
start.sh / stop.sh            macOS 和 Linux 后台启停
main.py                       本地启动、检查、进程管理
backend/app.py                路由、建表及资料就绪
backend/models.py             知识、记录、案例、行情缓存模型
backend/seed_knowledge.py      知识库哈希同步
backend/services/             模型传输与共享词法检索
backend/modules/assessment/   原题库及新增教学题
backend/modules/learning/     知识、推荐、统一主题、视频
backend/modules/chat/         知识检索与流式问答
backend/modules/simulation/   案例、资料截止日期及评分
backend/modules/decision/     研报、指标、行情、关注列表
frontend/                     页面、匿名标识、定级与跳转
scripts/audit_videos.py        视频公开元数据核查工具
tests/                        临时数据库单元/API/UI 回归
Dockerfile / compose.yaml     本地容器准备
.github/workflows/checks.yml  回归及容器构建/健康检查
```

## 验证与容器

```bash
uv run --no-sync python -m unittest discover -v
uv run --no-sync python -m compileall -q backend frontend scripts main.py
```

测试使用临时 SQLite 和模拟外部服务，覆盖用户隔离、重启持久化、作答快照和页面操作。

使用 Docker Compose 启动本地服务：

```bash
docker compose config --quiet
docker compose up --build -d --wait
docker compose logs -f
docker compose down
```

容器将 `/data/finaca.db` 保存到 `welmate-data` 卷，前后端端口绑定到宿主机的回环地址。GitHub Actions 在 push 和 pull request 时运行测试、构建容器并检查服务健康状态。
