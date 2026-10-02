# 二期数据来源与使用记录

核对日期：2026-10-02。以下区分接口文档、成功数据调用、资料内容审校；三者不能相互替代。

## 股票资料的选择

| 候选 | 本轮观察 | 当前使用 |
|---|---|---|
| Tushare Pro | 官方 HTTP 文档、字段定义、权限说明可查；有 Token/积分/独立接口权限要求 | 实现为主源；没有 Token，真实成功调用待验收 |
| 东方财富网页接口 | 少量只读试查返回带日期数值；未确认项目再展示授权 | 不作为产品数据源，试查数值未入正式数据库 |
| 腾讯网页行情接口 | 少量只读试查可访问；未取得面向本项目的稳定接口/字段/使用协议保证 | 未接入；试查数值未入正式数据库 |
| 本地旧缓存、用户录入 | 来源和日期可显示；不能代表当前行情 | 降级时分别标明旧缓存或手工资料，不混作网络成功响应 |

主源选择依据是文档、字段和权限路径明确，并非声称数据免费、实时或已通过实测。[Tushare 用户协议](https://tushare.pro/document/2?doc_id=409)及具体接口权限以服务商当前说明为准。东方财富对复制、传播网站内容和行情有许可要求，因此本项目未把可访问的网页接口当作可再展示授权。[东方财富声明](https://about.eastmoney.com/home/disclaimer)、[服务协议](https://about.eastmoney.com/home/protocol)。

没有购买权限、注册外部账户或共享 Token；需要服务商凭据的验收待使用者配置后完成。

| 官方文档 | 产品用途和口径 |
|---|---|
| [HTTP 调取说明](https://tushare.pro/document/2?doc_id=40) | POST JSON；按 `fields/items` 对齐，2002 代表权限问题；实现使用 HTTPS，实际成功响应待验收 |
| [股票列表](https://tushare.pro/document/2?doc_id=25) | `stock_basic`，正常上市股票名称与代码；限制沪深北普通 A 股 |
| [交易日历](https://tushare.pro/document/2?doc_id=26) | `trade_cal`，用 SSE 日历判断日期；不据此推断个股停牌 |
| [日线行情](https://tushare.pro/document/2?doc_id=27) | `daily` 未复权收盘价/涨跌幅；成交量为手、成交额为千元；交易日期独立显示 |
| [每日指标](https://tushare.pro/document/2?doc_id=32) | `daily_basic`，PE TTM/PB/换手率；只选同股票同交易日记录，缺失不填默认值 |
| [每日停复牌](https://tushare.pro/document/2?doc_id=214) | `suspend_d`；查不到权限时标明不能验证停牌 |
| [上市公司公告](https://tushare.pro/document/2?doc_id=176) | `anns_d`，近三十天最多展示二十条，单独权限；保留披露日期及原文 URL，内容以原始披露为准 |

成交量变化比较最近两条可用日线，不保证是两个连续日历日。十五分钟行情缓存、强制刷新一分钟冷却；股票基础/日历一天、公告一小时缓存。失败时最多使用抓取时间不超过三十天的旧行情缓存，原始交易日期和失败原因均显示。未接入泛财经新闻聚合。

## 教材及测评

原知识 JSONL 包含 710 条记录，保留各条教材/机构来源；不是本轮重新逐条验证的资料。新增二十题在 `assessment/supplemental.py` 内标明知识卡片 ID、解释和校核日期，总题库 102 道。区分度和分级质量待学习者试用。

局部校正 `INV-ch4-01`、`JRSC-FUND-03`、`investor-fund-04`、`GRLC-ch11-02`、`GRLC-ch3-01` 的成本/保本/类别排序/实际收益率及复利计算条件，并在源记录保留 `content_review`。相关依据为 [Investor.gov 基金与 ETF 特征](https://www.investor.gov/introduction-investing/general-resources/news-alerts/alerts-bulletins/characteristics-mutual-funds-exchange-traded-funds)、[复利计算器](https://www.investor.gov/financial-tools-calculators/calculators/compound-interest-calculator)及原教材；算术示例按明确假设复算。其余卡片、问答和切块仍需批量审校。

## 视频

`learning/data/bilibili_finance_learning_videos_all.json` 保存原 51 条索引。`video_audit.json` 保存元数据核查状态，现为一条 unconfirmed、五十条 pending；平台请求失败后停止批量调用。原作者、时长与摘要在核验前属于索引声明。

运行 `uv run --no-sync python scripts/audit_videos.py --limit 5` 可逐批尝试公开元数据；不可访问或限流时停止，不绕过限制。自动匹配只涉及标题/作者/时长/发布日期，主题、难度和摘要需人工观看。失效或明确不匹配资源不进入推荐。

## 历史案例

案例以公开材料的发布日期控制知识边界，判断截止日期可以晚于事件发生日。十个历史资料案例和一个教学假设；后续资料只在作答后展示。官方资料已核对，团队两人交叉审校尚未完成。以下来源直接来自当前案例库：

| ID / 案例 | 判断截止 | 当时来源（公开日） | 后续复盘来源（公开日） |
|---|---|---|---|
| 1 / 2008 年金融危机 — 流动性冲击 | 2008-10-08 | [美联储：2008 年 9 月会议纪要（10 月 7 日公开）](https://www.federalreserve.gov/monetarypolicy/fomcminutes20080916.htm)（2008-10-07） | [美联储：雷曼事件的教训](https://www.federalreserve.gov/newsevents/testimony/bernanke20100420a.htm)（2010-04-20） |
| 2 / 2020 年疫情冲击 — 波动中的判断依据 | 2020-03-16 | [美联储：2020 年 3 月 15 日声明](https://www.federalreserve.gov/newsevents/pressreleases/monetary20200315a.htm)（2020-03-15） | [SEC：复杂金融产品声明](https://www.sec.gov/newsroom/speeches-statements/clayton-blass-hinman-redfearn-complex-financial-products-2020-10-28)（2020-10-28） |
| 3 / 融资情境 — 杠杆如何放大损失 | 教学假设（无历史判断日期） | [SEC：保证金风险（机制参考，非历史行情）](https://www.sec.gov/files/investor/alerts/ib_marginaccounts.pdf)（机制参考） | [计算依据：题目给定数值](https://www.sec.gov/files/investor/alerts/ib_marginaccounts.pdf)（机制参考） |
| 4 / 2008 年货币市场基金 — 净值与赎回风险 | 2008-10-02 | [SEC：Reserve Fund 问答](https://www.sec.gov/divisions/investment/guidance/reservefundmmffaq.htm)（2008-10-01） | [SEC：2010 年基金规则改革](https://www.sec.gov/newsroom/press-releases/2010-14-sec-approves-money-market-fund-reforms-better-protect-investors)（2010-01-27） |
| 5 / 2009 年杠杆 ETF 提示 — 每日目标与长期收益 | 2009-08-19 | [SEC/FINRA：杠杆及反向 ETF 风险](https://www.sec.gov/files/investor/pubs/leveragedetfs-alert.htm)（2009-08-18） | [SEC：复杂产品与市场压力](https://www.sec.gov/newsroom/speeches-statements/clayton-blass-hinman-redfearn-complex-financial-products-2020-10-28)（2020-10-28） |
| 6 / 2010 年闪电崩盘 — 初步报告不是完整结论 | 2010-05-19 | [SEC/CFTC：初步调查发布](https://www.sec.gov/newsroom/press-releases/2010-81-sec-cftc-release-preliminary-findings-review-may-6-market-events)（2010-05-18） | [SEC/CFTC：后续联合报告](https://www.sec.gov/news/report/2010/marketevents-report.pdf)（2010-09-30） |
| 7 / 2020 年原油期货 — 负价格与交割机制 | 2020-04-09 | [CME：负价格清算准备](https://www.cmegroup.com/notices/clearing/2020/04/Chadv20-152.html)（2020-04-08） | [CFTC：WTI 历史事件报告](https://www.cftc.gov/media/5296/InterimStaffReportNYMEX_WTICrudeOil/download)（2020-11-23） |
| 8 / 2021 年社交媒体热股 — 热度不是证据 | 2021-01-28 | [SEC：市场波动声明](https://www.sec.gov/newsroom/speeches-statements/joint-statement-ongoing-market-volatility-2021-01-27)（2021-01-27） | [SEC：2021 年波动事件回顾](https://www.sec.gov/newsroom/speeches-statements/gensler-gamestop-market-volatility-012622)（2022-01-26） |
| 9 / 2022 年加息 — 债券风险与投资期限 | 2022-03-17 | [美联储：2022 年 3 月声明](https://www.federalreserve.gov/newsevents/pressreleases/monetary20220316a.htm)（2022-03-16） | [美联储：2022 年 6 月声明](https://www.federalreserve.gov/newsevents/pressreleases/monetary20220615a.htm)（2022-06-15） |
| 10 / 2023 年硅谷银行 — 存款与股权区别 | 2023-03-14 | [FDIC：存款转移及保护范围](https://www.fdic.gov/news/press-releases/2023/pr23019.html)（2023-03-13） | [美联储：硅谷银行监督审查](https://www.federalreserve.gov/publications/files/svb-review-20230428.pdf)（2023-04-28） |
| 11 / 2024 年退市制度 — 单一指标与风险误读 | 2024-04-13 | [上交所转载：严格执行退市制度意见](https://www.sse.com.cn/home/component/news/c/c_20240412_10753177.shtml)（2024-04-12） | [上交所转载：退市信息误读答问](https://www.sse.com.cn/home/component/news/c/c_20241224_10767119.shtml)（2024-12-23） |
