"""Grounded chat with bounded context and SSE sources/delta/error/done events."""
import json
from typing import Literal
from fastapi import APIRouter
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, Field, SecretStr
from backend.config import DEFAULT_REASONING_EFFORT
from backend.services import llm
from backend.services.retrieval import retrieve, build_messages, fallback


class ChatRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def handle(request):
            try:
                return await handler(request)
            except RequestValidationError as error:
                # Validation errors may include the full JSON request body, including the API key.
                detail = [{key: issue[key] for key in ('loc', 'msg', 'type')} for issue in error.errors()]
                return JSONResponse({'detail': detail}, status_code=422)

        return handle


router = APIRouter(route_class=ChatRoute)


class Message(BaseModel):
    role: Literal['user','assistant']
    content: str = Field(min_length=1,max_length=8000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1,max_length=8000)
    provider: llm.ProviderName = llm.DEFAULT_PROVIDER
    model: str | None = Field(default=None,max_length=100)
    api_key: SecretStr | None = Field(default=None, max_length=256)
    reasoning_effort: Literal['low','medium','high','max'] | None = None
    level: Literal['','L1','L1.5','L2','L2.5','L3'] = ''
    history: list[Message] = Field(default_factory=list,max_length=12)


def prepare(req):
    history = [m.model_dump() for m in req.history]
    documents = retrieve(req.message, history)
    sources = [{k:d[k] for k in ('id','title','source','kind')} for d in documents]
    messages = build_messages(req.message, history, documents, req.level, inline_history=req.provider == 'kimi')
    default_effort = DEFAULT_REASONING_EFFORT if req.provider == llm.DEFAULT_PROVIDER else 'low'
    kwargs = dict(
        provider=req.provider,
        model=req.model or llm.default_model(req.provider),
        api_key=req.api_key.get_secret_value() if req.api_key else None,
        reasoning_effort=req.reasoning_effort or default_effort,
    )
    return documents,sources,messages,kwargs


@router.get('/providers')
def chat_providers():
    providers = []
    for name, config in llm.PROVIDERS.items():
        model = llm.default_model(name)
        providers.append(dict(id=name, label=config.label, model=model, api_key_env=config.api_key_env,
                              supports_reasoning_effort=llm.supports_reasoning_effort(name, model)))
    return {'default_provider': llm.DEFAULT_PROVIDER, 'providers': providers}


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
