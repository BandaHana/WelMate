"""Transparent local analysis: comparisons and evidence, without market forecasts."""
import re


def report_evidence(content):
    sentences = []
    for match in re.finditer(r'[^。！？!?\n]+[。！？!?]?',content):
        text=match.group().strip()
        if len(text) < 4:
            continue
        start=match.start()+len(match.group())-len(match.group().lstrip())
        sentences.append(dict(id=f'E{len(sentences)+1}',text=text,start=start,end=start+len(text)))
    risk=[];positive=[]
    for sentence in sentences:
        text=sentence['text']
        if any(w in text for w in ('风险','下降','下滑','亏损','不确定','诉讼','违约','减少','恶化')):
            risk.append(sentence)
        elif any(w in text for w in ('增长','改善','增加','提升','盈利','上升')):
            positive.append(sentence)
    return sentences,risk[:8],positive[:8]


def analyze_metrics(req):
    facts=[];missing=[]
    for field,label in [('price','价格'),('change_pct','涨跌幅'),('pe','市盈率'),('industry_pe','行业市盈率'),('roe','净资产收益率'),('debt_ratio','资产负债率')]:
        value=getattr(req,field)
        if value is None:
            missing.append(label)
        else:
            suffix='%' if field in ('change_pct','roe','debt_ratio') else ''
            facts.append(f'{label}：{value}{suffix}（用户提供）')
    comparisons=[]
    if req.pe is not None and req.industry_pe is not None:
        if req.pe <= 0 or req.industry_pe <= 0:
            comparisons.append('市盈率为零或负数，常规正市盈率比较不适用。')
        else:
            delta=round((req.pe/req.industry_pe-1)*100,2)
            comparisons.append(f'录入的市盈率相对行业值偏差 {delta:+.2f}%；需要核对口径及报告期一致性。')
    if req.price is not None and req.shares is not None:
        comparisons.append(f'按录入价格计算，{req.shares} 股名义金额为 {req.price*req.shares:.2f}，未包含费用。')
    return dict(symbol=req.symbol,name=req.name,verdict='指标核对完成',facts=facts,comparisons=comparisons,
                missing_fields=missing,source=req.source,as_of=req.as_of,
                limitations=['未核验用户提供数据的真实性或时效性。','仅凭这些指标不能确定买卖时点或未来收益。'])


def report_numbers(content):
    """Extract literal numbers and units with original offsets, never infer values."""
    result=[]
    pattern=r'(?<![0-9.])[+−-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:\s*(?:%|％|亿元|万元|亿|万|元|倍|个百分点|年|月|日))?'
    for match in re.finditer(pattern,content):
        start,end=match.span()
        context_start=max(0,start-35);context_end=min(len(content),end+35)
        result.append(dict(text=match.group(),start=start,end=end,context=content[context_start:context_end]))
        if len(result)>=100:break
    return result
