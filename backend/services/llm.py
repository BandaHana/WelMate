"""OpenAI-compatible model transports with provider-specific credentials."""
import os
from dataclasses import dataclass
from typing import Literal

from openai import APIStatusError, OpenAI
from dotenv import load_dotenv

load_dotenv()
ProviderName = Literal['deepseek', 'glm', 'kimi', 'qwen']
DEFAULT_PROVIDER: ProviderName = 'deepseek'


@dataclass(frozen=True)
class Provider:
    label: str
    api_key_env: str
    base_url_env: str
    base_url: str
    model_env: str
    default_model: str
    reasoning_models: tuple[str, ...] = ()
    additional_models: tuple[str, ...] = ()


PROVIDERS: dict[ProviderName, Provider] = {
    'deepseek': Provider(
        'DeepSeek', 'DEEPSEEK_API_KEY', 'DEEPSEEK_BASE_URL', 'https://api.deepseek.com',
        'DEFAULT_MODEL', 'deepseek-flash', additional_models=('deepseek-v4-pro',),
    ),
    'glm': Provider(
        '智谱 GLM', 'ZHIPU_API_KEY', 'ZHIPU_BASE_URL', 'https://open.bigmodel.cn/api/paas/v4',
        'ZHIPU_MODEL', 'glm-5.3-flash', reasoning_models=('glm-5.3', 'glm-5.3-flash', 'glm-5.3-flashx'),
    ),
    'kimi': Provider(
        'Kimi', 'MOONSHOT_API_KEY', 'MOONSHOT_BASE_URL', 'https://api.moonshot.cn/v1',
        'MOONSHOT_MODEL', 'kimi-k3.1-pro', reasoning_models=('kimi-k3.1-pro', 'kimi-k3.1-pro-highspeed', 'kimi-k3'),
    ),
    'qwen': Provider(
        '通义千问 Qwen', 'DASHSCOPE_API_KEY', 'DASHSCOPE_BASE_URL', 'https://dashscope.aliyuncs.com/compatible-mode/v1',
        'DASHSCOPE_MODEL', 'qwen-plus',
        additional_models=('qwen-flash', 'qwen-max', 'qwen3.7-plus', 'qwen3.8-flash', 'qwen4-max'),
    ),
}


class ModelUnavailable(RuntimeError):
    pass


class ToolsUnsupported(ModelUnavailable):
    pass


@dataclass
class ToolCall:
    id: str = ''
    name: str = ''
    arguments: str = ''


@dataclass(frozen=True)
class ToolTurn:
    calls: list[ToolCall]
    content: str | None
    reasoning_content: str | None

    def assistant_message(self):
        message = {
            'role': 'assistant', 'content': self.content,
            'tool_calls': [
                {'id': call.id, 'type': 'function', 'function': {'name': call.name, 'arguments': call.arguments}}
                for call in self.calls
            ],
        }
        if self.reasoning_content is not None:
            message['reasoning_content'] = self.reasoning_content
        return message


def _get_client(api_key=None, *, provider: ProviderName = DEFAULT_PROVIDER):
    config = PROVIDERS[provider]
    key = (api_key or '').strip() or os.getenv(config.api_key_env, '').strip()
    if not key:
        raise ModelUnavailable('未配置 API Key')
    base_url = os.getenv(config.base_url_env, '').strip() or config.base_url
    return OpenAI(api_key=key, base_url=base_url, timeout=60, max_retries=0)


def default_model(provider: ProviderName = DEFAULT_PROVIDER) -> str:
    config = PROVIDERS[provider]
    return os.getenv(config.model_env, '').strip() or config.default_model


def supports_reasoning_effort(provider: ProviderName, model: str) -> bool:
    return provider == 'deepseek' or model in PROVIDERS[provider].reasoning_models


def _completion_kwargs(*, model, reasoning_effort, messages, stream, provider=DEFAULT_PROVIDER,
                       tools=None, tool_choice=None):
    model = model or default_model(provider)
    result = dict(model=model, messages=messages, stream=stream)
    if reasoning_effort and supports_reasoning_effort(provider, model):
        if reasoning_effort == 'medium' and provider in ('glm', 'kimi'):
            reasoning_effort = 'high'
        result['reasoning_effort'] = reasoning_effort
        if provider in ('deepseek', 'glm'):
            result['extra_body'] = {'thinking': {'type': 'enabled'}}
    if tools:
        result['tools'] = tools
        if tool_choice:
            result['tool_choice'] = tool_choice
    return result


def _model_error(error, tools):
    if tools and isinstance(error, APIStatusError) and error.status_code in (400, 422):
        detail = error.message.lower()
        if any(term in detail for term in ('tool', 'function call', 'function_call', '工具')):
            return ToolsUnsupported('当前模型未接受工具请求')
    return ModelUnavailable('AI 服务暂不可用，请检查配置或稍后重试')


def complete(messages, *, model=None, api_key=None, reasoning_effort=None, provider=DEFAULT_PROVIDER,
             tools=None, tool_choice=None):
    try:
        with _get_client(api_key, provider=provider) as client:
            response = client.chat.completions.create(**_completion_kwargs(
                model=model, reasoning_effort=reasoning_effort, messages=messages, stream=False, provider=provider,
                tools=tools, tool_choice=tool_choice,
            ))
            choice = response.choices[0]
            message = choice.message
            if tools and message.tool_calls:
                if choice.finish_reason in ('length', 'content_filter') or any(
                    call.type != 'function' for call in message.tool_calls
                ):
                    raise ModelUnavailable()
                calls = [ToolCall(call.id, call.function.name, call.function.arguments) for call in message.tool_calls]
                return ToolTurn(calls, message.content, getattr(message, 'reasoning_content', None))
            if not message.content:
                raise ModelUnavailable('模型返回空内容')
            return message.content
    except Exception as error:
        raise _model_error(error, tools) from None


def stream_completion(messages, *, model=None, api_key=None, reasoning_effort=None, provider=DEFAULT_PROVIDER,
                      tools=None, tool_choice=None):
    calls = {}
    content = []
    reasoning = []
    truncated = False
    try:
        with _get_client(api_key, provider=provider) as client:
            with client.chat.completions.create(**_completion_kwargs(
                model=model, reasoning_effort=reasoning_effort, messages=messages, stream=True, provider=provider,
                tools=tools, tool_choice=tool_choice,
            )) as chunks:
                for chunk in chunks:
                    if not chunk.choices:
                        continue
                    choice = chunk.choices[0]
                    truncated |= choice.finish_reason in ('length', 'content_filter')
                    delta = choice.delta
                    if delta is None:
                        continue
                    if delta.content:
                        if tools:
                            content.append(delta.content)
                        yield delta.content
                    if tools:
                        thought = getattr(delta, 'reasoning_content', None)
                        if thought is not None:
                            reasoning.append(thought)
                        for part in delta.tool_calls or ():
                            if part.type not in (None, 'function'):
                                raise ModelUnavailable()
                            call = calls.setdefault(part.index, ToolCall())
                            call.id += part.id or ''
                            if part.function:
                                call.name += part.function.name or ''
                                call.arguments += part.function.arguments or ''
        if calls:
            if truncated:
                raise ModelUnavailable()
            yield ToolTurn(
                [calls[index] for index in sorted(calls)],
                ''.join(content) if content else None,
                ''.join(reasoning) if reasoning else None,
            )
    except Exception as error:
        raise _model_error(error, tools) from None
