"""Small-corpus Chinese/English lexical retrieval with explicit provenance."""
from .lexical import tokens
from backend.modules.learning.knowledge import get_cards, get_qa_pairs, get_rag_chunks, get_b_layer


def retrieve(question, history=(), limit=5):
    current = tokens(question)
    previous = next((m['content'] for m in reversed(history) if m['role'] == 'user'), '')
    contextual = tokens(previous) if len(current) < 8 else set()
    if not current:
        return []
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
