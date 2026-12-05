"""HTTP and SSE endpoints for the conversation agent."""
import json
from typing import Literal
from fastapi import APIRouter
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, Field, SecretStr
from backend.modules.agent.service import FinanceAgent
from backend.services import llm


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


def _agent(req: ChatRequest):
    return FinanceAgent(
        req.message,
        [message.model_dump() for message in req.history],
        level=req.level,
        provider=req.provider,
        model=req.model,
        api_key=req.api_key.get_secret_value() if req.api_key else None,
        reasoning_effort=req.reasoning_effort,
    )


@router.get('/providers')
def chat_providers():
    providers = []
    for name, config in llm.PROVIDERS.items():
        model = llm.default_model(name)
        model_ids = dict.fromkeys((model, config.default_model, *config.reasoning_models, *config.additional_models))
        providers.append(dict(
            id=name, label=config.label, model=model, api_key_env=config.api_key_env,
            supports_reasoning_effort=llm.supports_reasoning_effort(name, model),
            models=[dict(id=model_id, supports_reasoning_effort=llm.supports_reasoning_effort(name, model_id))
                    for model_id in model_ids],
        ))
    return {'default_provider': llm.DEFAULT_PROVIDER, 'providers': providers}


@router.post('/advice')
def advice(req: ChatRequest):
    return _agent(req).answer()


@router.post('/advice/stream')
def advice_stream(req: ChatRequest):
    agent = _agent(req)

    def generate():
        for kind, data in agent.events():
            if kind == 'keepalive':
                yield ': tool round complete\n\n'
            else:
                yield f'event: {kind}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n'

    return StreamingResponse(generate(), media_type='text/event-stream',
                             headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'})
