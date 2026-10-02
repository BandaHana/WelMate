"""Grounded chat with bounded context and SSE sources/delta/error/done events."""
import json
from typing import Literal
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from backend.config import DEFAULT_MODEL, DEFAULT_REASONING_EFFORT
from backend.services import llm
from backend.services.retrieval import retrieve, build_messages, fallback

router = APIRouter()


class Message(BaseModel):
    role: Literal['user','assistant']
    content: str = Field(min_length=1,max_length=8000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1,max_length=8000)
    model: str | None = Field(default=None,max_length=100)
    api_key: str | None = Field(default=None,max_length=256)
    reasoning_effort: Literal['low','medium','high','max'] | None = None
    level: Literal['','L1','L1.5','L2','L2.5','L3'] = ''
    history: list[Message] = Field(default_factory=list,max_length=12)


def prepare(req):
    history = [m.model_dump() for m in req.history]
    documents = retrieve(req.message, history)
    sources = [{k:d[k] for k in ('id','title','source','kind')} for d in documents]
    messages = build_messages(req.message, history, documents, req.level)
    kwargs = dict(model=req.model or DEFAULT_MODEL,api_key=req.api_key,reasoning_effort=req.reasoning_effort or DEFAULT_REASONING_EFFORT)
    return documents,sources,messages,kwargs


@router.post('/advice')
def advice(req: ChatRequest):
    documents,sources,messages,kwargs = prepare(req)
    grounded = bool(documents)
    degraded = False
    if not grounded:
        reply = fallback(documents)
    else:
        try:
            reply = llm.complete(messages,**kwargs)
        except llm.ModelUnavailable:
            reply = fallback(documents); degraded = True
    return dict(reply=reply,model=kwargs['model'],sources=sources,degraded=degraded,grounded=grounded)


def event(kind, data):
    return f'event: {kind}\ndata: {json.dumps(data,ensure_ascii=False)}\n\n'


@router.post('/advice/stream')
def advice_stream(req: ChatRequest):
    documents,sources,messages,kwargs = prepare(req)
    def generate():
        yield event('sources',sources)
        if not documents:
            yield event('delta',fallback(documents))
        else:
            try:
                received = False
                for delta in llm.stream_completion(messages,**kwargs):
                    received = True
                    yield event('delta',delta)
                if not received:
                    raise llm.ModelUnavailable()
            except llm.ModelUnavailable:
                yield event('error','AI 服务暂不可用，以下为知识库内容。')
                yield event('delta','\n\n'+fallback(documents))
        yield event('done',{})
    return StreamingResponse(generate(),media_type='text/event-stream',headers={'Cache-Control':'no-cache','X-Accel-Buffering':'no'})
