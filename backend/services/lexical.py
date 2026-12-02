"""Small, explicit financial alias dictionary and lexical matching."""
import re

ALIASES = {
    'pe': '市盈率',
    'pb': '市净率',
    'roe': '净资产收益率',
    'etf': '交易型开放式指数基金',
    'lpr': '贷款市场报价利率',
    'cpi': '居民消费价格指数',
    'gdp': '国内生产总值',
    'irr': '内部收益率',
    'reits': '不动产投资信托基金',
    'qdii': '合格境内机构投资者',
    'ipo': '首次公开发行',
    'qe': '量化宽松',
    '利滚利': '复利',
    '定期定额': '定投',
    '分散化': '分散投资',
    '市赚率': '市盈率',
    '最大回撤': '回撤 风险',
    '逆回购': '国债逆回购',
    '破净': '市净率',
    '打新': '新股申购',
    '降准': '存款准备金率',
}

ASCII_WORDS = re.compile(r'[a-z0-9]{2,}')
CHINESE_RUNS = re.compile(r'[\u4e00-\u9fff]+')


def alias_terms(text: str) -> list[str]:
    """按英文词和中文子串匹配别名，返回对应标准术语。"""
    text = text.lower()
    words = set(ASCII_WORDS.findall(text))
    return [term for alias, term in ALIASES.items() if alias in (words if alias.isascii() else text)]


def tokens(text) -> set[str]:
    value = str(text).lower()
    expanded = ' '.join([value, *alias_terms(value)])
    result = set(ASCII_WORDS.findall(expanded))
    for run in CHINESE_RUNS.findall(expanded):
        result.update(run[i:i+2] for i in range(len(run)-1))
    return result


def match_terms(text: str) -> set[str]:
    """子串匹配候选词：原始文本 + 同义词归一后的标准术语（多词按空白拆分）。"""
    value = str(text).lower()
    terms = {value}
    for alias in alias_terms(value):
        terms.update(alias.split())
    return {t for t in terms if t}


# ── 问句套话停用词（黑名单） ─────────────────────────────
# 把「复利的本质是什么」「基金定投是什么意思」这类整句还原成
# 内容关键词「复利」「基金定投」。按「长词优先」剔除。
# 注意：尚未接入 search / retrieve；先作为数据清洗的参照名单，
# 待知识库数据分析完成后再决定如何与词典/最长匹配配合。
STOPWORDS = (
    # 问句后缀 / 语气词
    "是什么意思", "什么意思", "是什么", "为什么", "怎么样", "咋样", "怎么", "如何",
    "吗", "呢", "啊", "呀", "吧",
    # 通用名词（非金融内容，容易造成误匹配）
    "本质", "意思", "区别", "不同", "优缺点", "好处", "坏处", "作用", "用途",
    "意义", "影响", "关系", "方法", "方式", "概念", "定义", "原因",
    # 问句前缀 / 请求语
    "什么是", "请", "请问", "帮我", "告诉我", "解释一下", "介绍一下", "讲讲", "说说", "请教",
    # 动词 / 计算后缀（仅多字，避免误伤「清算/结算/核算/精算/预算」）
    "怎么计算", "如何计算", "怎么算", "算一下", "算一算", "计算",
    # 高频虚词 / 代词 / 连词
    "什么", "多少", "哪", "谁", "是", "的", "了", "在", "有", "和", "与", "或", "及",
)


def strip_stopwords(text: str) -> str:
    """按「长词优先」剔除问句套话，返回剩余内容。

    例：strip_stopwords("复利的本质是什么") -> "复利"
        strip_stopwords("基金定投是什么意思") -> "基金定投"
    """
    value = str(text)
    for word in sorted(STOPWORDS, key=len, reverse=True):
        value = value.replace(word, "")
    return value
