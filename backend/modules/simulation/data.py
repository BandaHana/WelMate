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
