"""OpenAI-compatible model transports with provider-specific credentials."""
import os
from dataclasses import dataclass
from typing import Literal

from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()
SYSTEM_PROMPT = '你是个人理财学习助手财伴。用通俗、冷静的语言解释金融知识，说明结论依据和适用条件。非金融问题请引导回理财学习。'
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


def _completion_kwargs(*, model, reasoning_effort, messages, stream, provider=DEFAULT_PROVIDER):
    model = model or default_model(provider)
    result = dict(model=model, messages=messages, stream=stream)
    if reasoning_effort and supports_reasoning_effort(provider, model):
        if reasoning_effort == 'medium' and provider in ('glm', 'kimi'):
            reasoning_effort = 'high'
        result['reasoning_effort'] = reasoning_effort
        if provider in ('deepseek', 'glm'):
            result['extra_body'] = {'thinking': {'type': 'enabled'}}
    return result


def complete(messages, *, model=None, api_key=None, reasoning_effort=None, provider=DEFAULT_PROVIDER):
    try:
        with _get_client(api_key, provider=provider) as client:
            response = client.chat.completions.create(**_completion_kwargs(
                model=model, reasoning_effort=reasoning_effort, messages=messages, stream=False, provider=provider,
            ))
            text = response.choices[0].message.content
            if not text:
                raise ModelUnavailable('模型返回空内容')
            return text
    except Exception:
        raise ModelUnavailable('AI 服务暂不可用，请检查配置或稍后重试') from None


def stream_completion(messages, *, model=None, api_key=None, reasoning_effort=None, provider=DEFAULT_PROVIDER):
    try:
        with _get_client(api_key, provider=provider) as client:
            with client.chat.completions.create(**_completion_kwargs(
                model=model, reasoning_effort=reasoning_effort, messages=messages, stream=True, provider=provider,
            )) as chunks:
                for chunk in chunks:
                    delta = chunk.choices[0].delta if chunk.choices else None
                    if delta and delta.content:
                        yield delta.content
    except Exception:
        raise ModelUnavailable('AI 服务暂不可用，请检查配置或稍后重试') from None
