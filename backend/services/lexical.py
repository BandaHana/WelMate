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
