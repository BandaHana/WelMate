"""Risk exercises; scoring evaluates stated conditions, not future returns."""
CASES = [
    {
        'id':1, 'title':'2008 年金融危机 — 流动性冲击', 'year':2008,
        'background':'2008 年 9 月雷曼兄弟申请破产，金融市场融资压力加剧。假设你把短期生活备用金全部放进波动较大的资产，未来一个月还需要支付必要开支。',
        'question':'在这个情境中，最应先识别哪项风险？',
        'options':[{'key':'A','label':'资产价格下跌且短期用钱，可能被迫在不利时点卖出'},
                   {'key':'B','label':'大跌后一定立即反弹，因此没有流动性风险'},
                   {'key':'C','label':'只要是历史知名事件，就能准确预测市场底部'}],
        'answer':'A',
        'explanation':'短期必要开支与波动资产的期限不匹配，可能使你被迫出售资产。案例考察流动性需求识别，不根据后来走势判定买入或卖出的唯一正确时点。',
        'sources':[{'title':'美联储：2008 年危机与雷曼事件','url':'https://www.federalreserve.gov/boarddocs/rptcongress/annual08/sec1/c1.htm'},
                   {'title':'Investor.gov：投资期限与风险承受能力','url':'https://www.investor.gov/introduction-investing/getting-started/asset-allocation'}],
    },
    {
        'id':2,'title':'2020 年疫情冲击 — 波动中的判断依据','year':2020,
        'background':'2020 年疫情冲击引发金融市场波动。假设你持有的基金出现亏损，但还不知道自己的用款时间、资产集中程度和可承受损失。',
        'question':'评估是否调整持仓，首先应补充哪组信息？',
        'options':[{'key':'A','label':'投资期限、资金用途、风险承受能力与组合配置'},
                   {'key':'B','label':'只看当前跌幅，越跌就必然越值得买'},
                   {'key':'C','label':'只看朋友是否盈利，照搬朋友的仓位'}],
        'answer':'A',
        'explanation':'同一个市场情境，对短期需要用款和长期投资的人可能意味着不同选择。先明确期限和风险承受能力，再检查组合配置；仅凭跌幅或他人收益不足以支持个人决策。',
        'sources':[{'title':'美联储：2020 年疫情及金融环境','url':'https://www.federalreserve.gov/newsevents/pressreleases/monetary20200315a.htm'},
                   {'title':'Investor.gov：资产配置','url':'https://www.investor.gov/introduction-investing/getting-started/asset-allocation'}],
    },
    {
        'id':3,'title':'融资情境 — 杠杆如何放大损失','year':None,
        'background':'教学假设：你用自有资金 5 万元，加上借款 5 万元，买入总值 10 万元的证券。证券价值下跌 20%，暂不考虑利息、交易费用和强制平仓。',
        'question':'此时自有权益的损失比例是多少？',
        'options':[{'key':'A','label':'20%，与证券跌幅相同'},
                   {'key':'B','label':'40%，证券价值 8 万元扣除借款后剩 3 万元'},
                   {'key':'C','label':'0%，借款会自动抵消损失'}],
        'answer':'B',
        'explanation':'原有权益 5 万元，下跌后证券价值 8 万元，借款仍为 5 万元，因此权益剩 3 万元，损失为 2/5=40%。实际融资还可能涉及利息、追加保证金和强制平仓。此处为算术教学情境。',
        'sources':[{'title':'SEC：保证金账户风险说明','url':'https://www.sec.gov/files/investor/alerts/ib_marginaccounts.pdf'}],
    },
]


def get_all_cases():
    return CASES


def get_case_by_id(case_id):
    return next((c for c in CASES if c['id']==case_id), None)


def source(title, url, published):
    return dict(title=title, url=url, published=published)


def enrich(case, *, theme, difficulty, decision_at, known, fact, known_source, outcome, outcome_source):
    case.update(theme=theme, difficulty=difficulty, decision_at=decision_at,
                historical=case['year'] is not None, known_information=known,
                fact_question='哪项陈述得到判断时点材料的直接支持？',
                fact_options=[{'key':'A','label':fact}, {'key':'B','label':'材料证明该产品以后一定盈利'},
                              {'key':'C','label':'材料已排除所有损失和流动性风险'}],
                fact_answer='A', reason_question='主要判断依据是什么？',
                reason_options=[{'key':'A','label':'把公开事实、产品机制和个人用款条件结合起来检查风险'},
                                {'key':'B','label':'只要发生过类似事件，未来走势就完全相同'},
                                {'key':'C','label':'跟随热门观点，不需要核对资料和风险条件'}],
                reason_answer='A', sources=[known_source], outcome=outcome,
                outcome_sources=[outcome_source], alternative='如果资金期限、风险承受能力或产品条款不同，方案也可能不同；应先核对这些条件。',
                checked_at='2026-10-02', review_status='官方资料核对完成；团队交叉审校待完成',
                rubric=[{'dimension':'判断','max_score':4}, {'dimension':'事实识别','max_score':3}, {'dimension':'判断依据与风险意识','max_score':3}])


enrich(CASES[0], theme='风险与配置', difficulty='L1.5', decision_at='2008-10-08',
       known='美联储公开会议纪要已记录雷曼申请破产及市场担忧。题中的备用金用途是教学设定，不是市场数据。',
       fact='题中未来一个月需要支付必要开支',
       known_source=source('美联储：2008 年 9 月会议纪要（10 月 7 日公开）','https://www.federalreserve.gov/monetarypolicy/fomcminutes20080916.htm','2008-10-07'),
       outcome='2010 年美联储回顾了雷曼事件中的流动性问题；这不能证明某个投资者当时必然应买入或卖出。',
       outcome_source=source('美联储：雷曼事件的教训','https://www.federalreserve.gov/newsevents/testimony/bernanke20100420a.htm','2010-04-20'))
enrich(CASES[1], theme='风险与配置', difficulty='L1.5', decision_at='2020-03-16',
       known='3 月 15 日美联储声明指出疫情冲击经济并使全球金融条件受到显著影响。个人期限和仓位未知。', fact='个人资金期限和组合集中度尚未给出',
       known_source=source('美联储：2020 年 3 月 15 日声明','https://www.federalreserve.gov/newsevents/pressreleases/monetary20200315a.htm','2020-03-15'),
       outcome='SEC 在当年 10 月讨论了春季波动中复杂产品的损失和理解偏差。复盘应检查产品机制和自己的条件。',
       outcome_source=source('SEC：复杂金融产品声明','https://www.sec.gov/newsroom/speeches-statements/clayton-blass-hinman-redfearn-complex-financial-products-2020-10-28','2020-10-28'))
enrich(CASES[2], theme='衍生品', difficulty='L2', decision_at='教学假设（无历史判断日期）',
       known=CASES[2]['background'], fact='证券总值 10 万元中有 5 万元借款',
       known_source=source('SEC：保证金风险（机制参考，非历史行情）','https://www.sec.gov/files/investor/alerts/ib_marginaccounts.pdf','机制参考'),
       outcome='本题仅按所给数字复算：权益从 5 万元降至 3 万元；没有对应的历史市场结果。',
       outcome_source=source('计算依据：题目给定数值','https://www.sec.gov/files/investor/alerts/ib_marginaccounts.pdf','机制参考'))


def _options(choices):
    return [dict(key=key, label=label) for key, label in zip('ABC', choices)]


def add_case(
    id, title, year, theme, difficulty, decision_at, known, question, choices, answer,
    fact, explanation, known_source, outcome, outcome_source,
    *, fact_distractors=None, reason_choices=None, alternative=None, checked_at=None,
):
    case=dict(id=id,title=title,year=year,background=known,question=question,
              options=_options(choices),answer=answer,explanation=explanation)
    enrich(case,theme=theme,difficulty=difficulty,decision_at=decision_at,known=known,fact=fact,
           known_source=known_source,outcome=outcome,outcome_source=outcome_source)
    if fact_distractors is not None:
        case['fact_options'] = _options((fact, *fact_distractors))
    if reason_choices is not None:
        case['reason_options'] = _options(reason_choices)
    case['alternative'] = alternative or case['alternative']
    case['checked_at'] = checked_at or case['checked_at']
    CASES.append(case)


add_case(4,'2008 年货币市场基金 — 净值与赎回风险',2008,'基金','L1.5','2008-10-02',
 '截至 10 月 1 日，SEC 已说明 Reserve Primary Fund 净值降至每份 0.97 美元并暂停赎回支付。这里只使用该历史基金资料，不套用今天其他基金条款。',
 '把货币市场基金当成无风险银行存款，遗漏了什么？',
 ['净值损失与赎回流动性风险','收益越低越能保证本金','所有基金都有同样的存款保险'],'A',
 '历史材料中该基金净值低于每份 1 美元',
 '货币市场基金与银行存款是不同产品；应查看资产、赎回条款和适用保护，不能仅凭名称断言安全。',
 source('SEC：Reserve Fund 问答','https://www.sec.gov/divisions/investment/guidance/reservefundmmffaq.htm','2008-10-01'),
 '2010 年 SEC 改革货币市场基金规则，提高流动性等要求；后来的改革不能提前成为 2008 年的判断依据。',
 source('SEC：2010 年基金规则改革','https://www.sec.gov/newsroom/press-releases/2010-14-sec-approves-money-market-fund-reforms-better-protect-investors','2010-01-27'))
add_case(5,'2009 年杠杆 ETF 提示 — 每日目标与长期收益',2009,'衍生品','L3','2009-08-19',
 'SEC/FINRA 发布提示：许多杠杆和反向 ETF 每日重置，跨多个交易日的表现可能偏离指数累计收益的相应倍数。',
 '把两倍每日目标直接理解为一年收益两倍，为什么不充分？',
 ['每日重置与路径变化会影响累计结果','只要产品有 ETF 名称就保证盈利','持有越久越不会偏离'],'A',
 '公开提示谈到了每日重置和多日表现偏离',
 '应核对跟踪目标、重置周期、费用及路径风险。短期对冲也可能有用途，但需明确期限和机制。',
 source('SEC/FINRA：杠杆及反向 ETF 风险','https://www.sec.gov/files/investor/pubs/leveragedetfs-alert.htm','2009-08-18'),
 '2020 年 SEC 再次指出复杂产品在市场压力下可能与投资者预期不一致；并不表示每个产品都以相同方式表现。',
 source('SEC：复杂产品与市场压力','https://www.sec.gov/newsroom/speeches-statements/clayton-blass-hinman-redfearn-complex-financial-products-2020-10-28','2020-10-28'))
add_case(6,'2010 年闪电崩盘 — 初步报告不是完整结论',2010,'股票','L2','2010-05-19',
 'SEC 与 CFTC 于 5 月 18 日公布对 5 月 6 日异常市场事件的初步调查结果。题面没有给出最终报告。',
 '如何使用目前的调查材料？',
 ['确认报告阶段，区分初步观察与已证实因果','把初步发现视为永远有效的交易规则','只看跌幅就能认定单一原因'],'A',
 '此时公开的是初步调查结果',
 '报告阶段影响证据强度。市场微观结构、订单和流动性需要进一步资料，不能把观察直接当作单一因果。',
 source('SEC/CFTC：初步调查发布','https://www.sec.gov/newsroom/press-releases/2010-81-sec-cftc-release-preliminary-findings-review-may-6-market-events','2010-05-18'),
 '当年 9 月发布后续联合报告。补充报告提供了更多事件顺序资料，判断时尚不能使用这些后续内容。',
 source('SEC/CFTC：后续联合报告','https://www.sec.gov/news/report/2010/marketevents-report.pdf','2010-09-30'))
add_case(7,'2020 年原油期货 — 负价格与交割机制',2020,'衍生品','L3','2020-04-09',
 'CME 4 月 8 日公告说明：若主要能源价格继续趋近零，清算系统已有处理部分能源期权标的负价格的方案。公告不是负价格必然发生的预测。',
 '购买相关产品前应先核对什么？',
 ['合约到期、交割、保证金及产品是否允许负价格','价格不可能低于零，因此无须读条款','所有原油产品都完全等同于现货油价'],'A',
 '公告说明系统准备处理潜在的负价格',
 '期货、现货和基金可能有不同到期、移仓及交割规则；低报价本身不能排除额外风险。',
 source('CME：负价格清算准备','https://www.cmegroup.com/notices/clearing/2020/04/Chadv20-152.html','2020-04-08'),
 'CFTC 后续报告记录 4 月 20 日 WTI 近月合约出现负结算价格；题目不利用这个事后结果判断某次交易是否正确。',
 source('CFTC：WTI 历史事件报告','https://www.cftc.gov/media/5296/InterimStaffReportNYMEX_WTICrudeOil/download','2020-11-23'))
add_case(8,'2021 年社交媒体热股 — 热度不是证据',2021,'股票','L1.5','2021-01-28',
 'SEC 1 月 27 日声明正在监测股票及期权市场波动。网上讨论热度很高，但题面未提供企业财务、个人期限和承受能力。',
 '面对热门讨论，哪一步更合理？',
 ['核对披露、波动风险与自己的投资条件','讨论人数越多就越能保证收益','监管监测等于推荐买入'],'A',
 'SEC 声明的内容是监测市场波动',
 '监管关注不等于投资背书。热度、价格和企业价值属于不同信息，应分开核实。',
 source('SEC：市场波动声明','https://www.sec.gov/newsroom/speeches-statements/joint-statement-ongoing-market-volatility-2021-01-27','2021-01-27'),
 '2022 年 SEC 回顾 2021 年 1 月事件并讨论后续研究；后续研究不能当作当时已知事实。',
 source('SEC：2021 年波动事件回顾','https://www.sec.gov/newsroom/speeches-statements/gensler-gamestop-market-volatility-012622','2022-01-26'))
add_case(9,'2022 年加息 — 债券风险与投资期限',2022,'宏观','L2','2022-03-17',
 '美联储 3 月 16 日决定上调政策利率目标区间，并表示预期继续上调适当。未来利率路径和具体债券价格仍未知。',
 '准备购买债券基金，应该补充什么信息？',
 ['久期、信用质量、费用和个人用款期限','所有债券基金都保本','已知一次加息就能确定未来所有债券收益'],'A',
 '3 月声明已公布一次加息，而非未来完整路径',
 '利率风险与久期有关，信用、现金流和个人期限也重要；不能把债券基金等同于无波动存款。',
 source('美联储：2022 年 3 月声明','https://www.federalreserve.gov/newsevents/pressreleases/monetary20220316a.htm','2022-03-16'),
 '6 月美联储又发布政策调整声明；这个后续政策动作不应提前写入 3 月的题面。',
 source('美联储：2022 年 6 月声明','https://www.federalreserve.gov/newsevents/pressreleases/monetary20220615a.htm','2022-06-15'))
add_case(10,'2023 年硅谷银行 — 存款与股权区别',2023,'储蓄与信用','L2','2023-03-14',
 'FDIC 3 月 13 日公告说明转移硅谷银行存款至过渡银行，存款人得到保护，但股东和某些无担保债权人不受该安排保护。此为美国历史处置规则。',
 '“存款人受到保护”能推出股东也没有损失吗？',
 ['不能，存款、股权和债权的权利及保护范围不同','能，银行的所有资金都适用同样保护','只看银行名称就能判断保护范围'],'A',
 '公告明确区分存款人与股东等群体',
 '先分清持有的法律权利和适用地区制度。美国个案处置安排不能直接套用到中国存款或股票。',
 source('FDIC：存款转移及保护范围','https://www.fdic.gov/news/press-releases/2023/pr23019.html','2023-03-13'),
 '4 月美联储发表监督审查，进一步回顾该银行的风险管理及监督问题；不改变此前持有权利的区别。',
 source('美联储：硅谷银行监督审查','https://www.federalreserve.gov/publications/files/svb-review-20230428.pdf','2023-04-28'))
add_case(11,'2024 年退市制度 — 单一指标与风险误读',2024,'股票','L2','2024-04-13',
 '4 月 12 日公开的严格执行退市制度意见涉及不同退市标准及风险披露。题面未提供某家公司完整公告和适用过渡期。',
 '仅凭某家公司一项财务指标下滑，能否断言其必然退市？',
 ['不能，应核对适用规则、公告、审计及过渡安排','能，任何业绩下滑都意味着立即退市','退市制度与普通投资者无关'],'A',
 '题面没有给出完整公司资料及具体适用条件',
 '区分风险警示与终止上市，并根据事件时点的适用规则和公司披露核查，避免以单一指标代替完整判断。',
 source('上交所转载：严格执行退市制度意见','https://www.sse.com.cn/home/component/news/c/c_20240412_10753177.shtml','2024-04-12'),
 '12 月监管答问提醒，不能仅凭个别财务指标推断退市，ST 与 *ST 也有区别；这是后续解释资料。',
 source('上交所转载：退市信息误读答问','https://www.sse.com.cn/home/component/news/c/c_20241224_10767119.shtml','2024-12-23'))

add_case(
    id=12, title='财务报表核对 — 净利润增长与经营现金流转负', year=None,
    theme='财务', difficulty='L2.5', decision_at='教学假设（无历史判断日期）',
    known=(
        '假设甲公司合并报表显示，上年净利润为 800 万元，经营活动现金流量净额为 700 万元。'
        '本年两项数据分别为 1,200 万元和负 200 万元。本年附注列示折旧 200 万元、'
        '经营性应收项目增加 1,600 万元，其他调节项合计为零。'
    ),
    question='仅凭这两期报表，如何判断公司的利润和经营收现情况？',
    choices=[
        '净利润增长，但经营现金流量净额由正转负，应核对附注并追踪应收款回收情况',
        '净利润增长，足以确认本年的销售回款也同步改善',
        '经营现金流量净额为负，说明本年利润表实际应该列报亏损',
    ],
    answer='A',
    fact='净利润同比增加 400 万元，经营活动现金流量净额同比减少 900 万元',
    fact_distractors=('净利润同比增加 400 万元，经营活动现金流量净额同比减少 200 万元',
                      '净利润同比增加 900 万元，经营活动现金流量净额同比减少 400 万元'),
    reason_choices=(
        '折旧减少利润但当期不付现，应加回。经营性应收增加占用现金，应扣减',
        '折旧当期要付现，应扣减。经营性应收增加代表收到了现金，应加回',
        '折旧和经营性应收都已反映在净利润中，核对经营现金时两项都无需调整',
    ),
    explanation='利润表与现金流量表的计量口径不同。同一期间利润增长、经营现金净额下降，提示需要核对利润如何转化为现金，并结合附注排查回款变化。',
    known_source=source('上交所投教：《读懂上市公司定期报告》问答手册',
                        'https://edu.sse.com.cn/attention/c/5699160.shtml', '2022-03-16'),
    outcome='按题设附注复算，1,200 ＋ 200 − 1,600 ＝ −200 万元，与报表列示的经营活动现金流量净额一致。',
    outcome_source=source('财政部：《企业会计准则第31号——现金流量表》第十六条',
                          'https://kjs.mof.gov.cn/zt/kjzzss/kuaijizhunzeshishi/200806/t20080618_46250.htm', '2006-03-09'),
    alternative='进一步查看应收款账龄、信用政策和期后回款，判断差异是否来自正常账期或回款恶化。',
    checked_at='2026-11-21',
)

add_case(
    id=13, title='医疗保险 — 看清等待期和免责条款', year=None,
    theme='保险', difficulty='L1', decision_at='教学假设（无历史判断日期）',
    known=(
        '小林想为住院费用增加保障，同时保留应急储蓄。某一年期医疗险约定，自保单生效起有 30 天等待期，'
        '等待期内首次因病住院的费用不予赔付。条款另将美容整形费用列为免责，宣传页只写了「保单生效即有保障」。'
        '假设小林在保单生效后的第 20 天首次因病住院。'
    ),
    question='按题设条款，这份医疗险会报销小林第 20 天的疾病住院费用吗？',
    choices=[
        '不会，这次住院发生在疾病等待期内',
        '会，保单生效后发生的疾病住院都在保障范围内',
        '会，只要等第 30 天过后再报案就能赔付',
    ],
    answer='A',
    fact='题中约定从保单生效起计算 30 天疾病等待期',
    fact_distractors=('题中约定从出院之日起计算 30 天等待期', '题中把美容整形列入了保障范围'),
    reason_choices=(
        '能否赔付要按合同核对保障范围、等待期和免责情形',
        '能否赔付只需看保费交了多少',
        '能否赔付以宣传页有没有提到限制为准',
    ),
    explanation='按题设，保单生效后仍有疾病等待期，改在等待期结束后报案也不会改变住院的发生日期。应急储蓄可用于支付保单暂时无法覆盖的费用。',
    known_source=source('金融监管总局河北监管局：关于防范保险理赔风险的提示',
                        'https://www.nfra.gov.cn/branch/hebei/view/pages/common/ItemDetail.html?docId=1140864&itemId=1820', '2023-12-14'),
    outcome='按同一假设，即使小林在第 40 天做美容整形，过了等待期也仍适用美容整形的免责条款。',
    outcome_source=source('国家金融监督管理总局：《保险销售行为管理办法》第二十五、二十六条',
                          'https://www.nfra.gov.cn/cn/view/pages/rulesDetail.html?docId=1129945', '2023-09-20'),
    alternative='投保前请销售方说明保障对象和关键限制，再根据保障缺口与近期用款需要分别安排保险与应急储蓄。',
    checked_at='2026-11-21',
)

# Vary option positions without changing their meaning or historical cutoff.
for case in CASES[3:]:
    for n,(field,answer_field) in enumerate([('options','answer'),('fact_options','fact_answer'),('reason_options','reason_answer')]):
        old=case[field]
        answer_text=next(o['label'] for o in old if o['key']==case[answer_field])
        offset=(case['id']+n)%len(old)
        ordered=old[offset:]+old[:offset]
        case[field]=[dict(key=k,label=o['label']) for k,o in zip('ABC',ordered)]
        case[answer_field]=next(o['key'] for o in case[field] if o['label']==answer_text)
