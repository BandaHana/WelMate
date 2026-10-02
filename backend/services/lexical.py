"""Small, explicit financial alias dictionary and lexical matching."""
import re

ALIASES = {
    '利滚利':'复利', '定期定额':'定投', '分散化':'分散投资',
    'pe':'市盈率', 'pb':'市净率', 'roe':'净资产收益率',
    'etf':'交易型开放式指数基金', '市赚率':'市盈率',
}


def tokens(text):
    value=str(text).lower()
    for alias,canonical in ALIASES.items():
        if re.search(r'(?<![a-z0-9])'+alias+r'(?![a-z0-9])',value) if alias.isascii() else alias in value:
            value+=' '+canonical
    result=set(re.findall(r'[a-z0-9]{2,}',value))
    for run in re.findall(r'[\u4e00-\u9fff]+',value):
        result.update(run[i:i+2] for i in range(len(run)-1))
    return result
