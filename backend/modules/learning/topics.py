"""Shared learning topics; legacy labels remain readable."""
TOPICS = {
    '风险与配置': ['风险', '配置', '分散', '期限', '流动性', '投资组合'],
    '基金': ['基金', '定投', 'ETF', '净值'],
    '股票': ['股票', '证券', '退市', '股息', '交易'],
    '衍生品': ['杠杆', '融资', '期货', '期权', '保证金', '衍生'],
    '宏观': ['通胀', '利率', '宏观', '经济', '货币政策'],
    '财务': ['财务', '利润', '现金流', '估值', '市盈率'],
    '储蓄与信用': ['储蓄', '存款', '信用', '债务', '银行'],
    '保险': ['保险', '保障'],
}


def topic_tags(text):
    value = str(text).lower()
    return [topic for topic, words in TOPICS.items() if any(w.lower() in value for w in words)] or ['风险与配置']
