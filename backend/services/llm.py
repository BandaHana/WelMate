"""DeepSeek transport; errors are sanitized before reaching the UI."""
import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()
SYSTEM_PROMPT = '你是个人理财学习助手财伴。用通俗、冷静的语言解释金融知识，说明结论依据和适用条件。非金融问题请引导回理财学习。'


class ModelUnavailable(RuntimeError):
    pass


def _get_client(api_key=None):
    key = (api_key or os.getenv('DEEPSEEK_API_KEY') or '').strip()
    if not key:
        raise ModelUnavailable('未配置 API Key')
    return OpenAI(api_key=key, base_url=os.getenv('DEEPSEEK_BASE_URL','https://api.deepseek.com'), timeout=60, max_retries=0)


def _default_model():
    return os.getenv('DEFAULT_MODEL', 'deepseek-flash')


def _completion_kwargs(*, model, reasoning_effort, messages, stream):
    result = dict(model=model or _default_model(), messages=messages, stream=stream)
    if reasoning_effort:
        result['reasoning_effort'] = reasoning_effort
        result['extra_body'] = {'thinking': {'type':'enabled'}}
    return result


def complete(messages, *, model=None, api_key=None, reasoning_effort=None):
    try:
        with _get_client(api_key) as client:
            response = client.chat.completions.create(**_completion_kwargs(model=model,reasoning_effort=reasoning_effort,messages=messages,stream=False))
            text = response.choices[0].message.content
            if not text:
                raise ModelUnavailable('模型返回空内容')
            return text
    except Exception:
        raise ModelUnavailable('AI 服务暂不可用，请检查配置或稍后重试') from None


def stream_completion(messages, *, model=None, api_key=None, reasoning_effort=None):
    try:
        with _get_client(api_key) as client:
            with client.chat.completions.create(**_completion_kwargs(model=model,reasoning_effort=reasoning_effort,messages=messages,stream=True)) as chunks:
                for chunk in chunks:
                    if chunk.choices and chunk.choices[0].delta.content:
                        yield chunk.choices[0].delta.content
    except Exception:
        raise ModelUnavailable('AI 服务暂不可用，请检查配置或稍后重试') from None
