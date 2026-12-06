"""Small-corpus Chinese/English lexical retrieval with explicit provenance."""
from .lexical import match_terms, strip_stopwords, tokens
from backend.modules.learning.knowledge import get_cards, get_qa_pairs, get_rag_chunks, get_b_layer


def _build_docs():
    docs = []
    for c in get_cards():
        text = '\n'.join(str(c.get(k) or '') for k in ('plain_definition','detail','example','official_override'))
        docs.append(dict(id=c['id'], title=c['title'], source=c.get('theory_source') or '', text=text, kind='knowledge_card'))
    for q in get_qa_pairs():
        docs.append(dict(id=q['id'], title=q['question'], source=q.get('source') or '', text=q['answer'], kind='qa_pair'))
    for r in get_rag_chunks():
        docs.append(dict(id=r['id'], title=' / '.join(r.get('topic_tags') or []), source=r.get('source') or '', text=r['text'], kind='rag_chunk'))
    for b in get_b_layer():
        docs.append(dict(id=b['id'], title=b['topic'], source=b.get('source') or '', text=(b.get('content') or '')+'\n用途：'+(b.get('usage_note') or ''), kind='b_layer_insight'))
    return docs


def _substring_retrieve(kw, docs):
    terms = match_terms(kw)
    ranked = []
    for doc in docs:
        if any(t in doc['title'].lower() for t in terms):
            score = 30
        elif any(t in doc['text'].lower() for t in terms):
            score = 10
        else:
            continue
        if doc['kind'] == 'b_layer_insight':
            score *= .5
        ranked.append((score, doc))
    return ranked


def _token_retrieve(kw, docs, history, limit):
    current = tokens(kw)
    if not current:
        return []
    previous = next((m['content'] for m in reversed(history) if m['role'] == 'user'), '')
    contextual = tokens(previous) if len(current) < 8 else set()
    ranked = []
    for doc in docs:
        title = tokens(doc['title'])
        body = tokens(doc['text'])
        matches = current & (title | body)
        score = len(current & title)*4 + len(current & body) + len(contextual & (title | body))*.4
        if not matches or score < 2:
            continue
        if doc['kind'] == 'b_layer_insight':
            score *= .5
        ranked.append((score, doc))
    ranked.sort(key=lambda pair: pair[0], reverse=True)
    return [d for _, d in ranked[:limit]]


def retrieve(question, history=(), limit=5):
    q = question.strip().lower()
    if not q:
        return []
    docs = _build_docs()

    # 1. 原始词精确子串命中（含同义词）
    ranked = _substring_retrieve(q, docs)

    # 2-3. 剔除黑名单套话后，再子串命中并合并（同一 id 保留最高分）
    cleaned = strip_stopwords(q).strip()
    if cleaned and cleaned != q:
        ranked += _substring_retrieve(cleaned, docs)

    best = {}
    for score, doc in ranked:
        if doc['id'] not in best or score > best[doc['id']][0]:
            best[doc['id']] = (score, doc)
    ranked = list(best.values())

    if not ranked:
        # 4. 分词词重叠兜底
        return _token_retrieve(cleaned or q, docs, history, limit)

    ranked.sort(key=lambda p: p[0], reverse=True)
    return [d for _, d in ranked[:limit]]
