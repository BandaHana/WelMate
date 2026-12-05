"""Orchestrate a conversation turn and its local tool calls."""
import json

from backend.config import DEFAULT_REASONING_EFFORT
from backend.services import llm
from backend.services.retrieval import retrieve

from .prompt import TOOL_RULES, build_messages, fallback
from .tools import TOOL_SCHEMAS, run_tool

MAX_TOOL_ROUNDS = 2
MAX_TOOL_CALLS_PER_ROUND = 4
MODEL_UNAVAILABLE = 'AI 服务暂不可用。'


class FinanceAgent:
    def __init__(self, question, history, *, level='', provider=llm.DEFAULT_PROVIDER, model=None,
                 api_key=None, reasoning_effort=None):
        self.model = model or llm.default_model(provider)
        default_effort = DEFAULT_REASONING_EFFORT if provider == llm.DEFAULT_PROVIDER else 'low'
        self.model_options = dict(
            provider=provider, model=self.model, api_key=api_key, reasoning_effort=reasoning_effort or default_effort,
        )
        self.documents = retrieve(question, history)
        self.source_numbers = {
            (doc['kind'], doc['id']): number for number, doc in enumerate(self.documents, 1)
        }
        # Historical replies from the browser do not carry the providers' original reasoning fields.
        inline_history = provider == 'kimi' or (
            provider == 'deepseek' and any(message['role'] == 'assistant' for message in history)
        )
        self.messages = build_messages(question, history, self.documents, level, inline_history=inline_history)

    def _sources(self, offset=0):
        return [{key: doc[key] for key in ('id', 'title', 'source', 'kind')} for doc in self.documents[offset:]]

    def _search_knowledge(self, query):
        results = []
        for doc in retrieve(query, limit=3):
            key = doc['kind'], doc['id']
            if key not in self.source_numbers:
                self.documents.append(doc)
                self.source_numbers[key] = len(self.documents)
            results.append(dict(doc, number=self.source_numbers[key], text=doc['text'][:1800]))
        return results

    def _model_output(self, messages, *, stream, options, allow_plain_retry):
        def read(turn_messages, turn_options):
            if stream:
                yield from llm.stream_completion(turn_messages, **self.model_options, **turn_options)
            else:
                output = llm.complete(turn_messages, **self.model_options, **turn_options)
                if isinstance(output, llm.ToolTurn) and output.content:
                    yield output.content
                yield output

        received = False
        try:
            for output in read(messages, options):
                received = True
                yield output
        except llm.ToolsUnsupported:
            if received or not allow_plain_retry:
                raise
            yield from read(self.messages, {})

    def events(self, *, stream=True):
        yield 'sources', self._sources()
        received = False
        system = {'role': 'system', 'content': self.messages[0]['content'] + TOOL_RULES}
        messages = [system, *self.messages[1:]]
        try:
            for round_index in range(MAX_TOOL_ROUNDS + 1):
                options = {'tools': TOOL_SCHEMAS}
                if round_index == MAX_TOOL_ROUNDS:
                    options['tool_choice'] = 'none'
                tool_turn = None
                answered = False
                for output in self._model_output(messages, stream=stream, options=options,
                                                 allow_plain_retry=round_index == 0):
                    if isinstance(output, llm.ToolTurn):
                        tool_turn = output
                    elif output:
                        received = answered = True
                        yield 'delta', output

                if tool_turn is None:
                    if not answered:
                        raise llm.ModelUnavailable()
                    break

                calls = tool_turn.calls
                call_ids = {call.id for call in calls}
                if (round_index == MAX_TOOL_ROUNDS or not 0 < len(calls) <= MAX_TOOL_CALLS_PER_ROUND
                        or '' in call_ids or len(call_ids) != len(calls)):
                    raise llm.ModelUnavailable()

                offset = len(self.documents)
                messages = [*messages, tool_turn.assistant_message()]
                for call in calls:
                    result = run_tool(call.name, call.arguments, self._search_knowledge)
                    messages.append({
                        'role': 'tool', 'tool_call_id': call.id, 'content': json.dumps(result, ensure_ascii=False),
                    })
                sources = self._sources(offset)
                if sources:
                    yield 'sources', sources
                else:
                    yield 'keepalive', None
        except llm.ModelUnavailable:
            yield 'error', 'AI 回答中断。' if received else MODEL_UNAVAILABLE
            yield 'delta', '\n\n' + fallback(self.documents)
        yield 'done', {}

    def answer(self):
        parts = []
        degraded = False
        for kind, data in self.events(stream=False):
            if kind == 'error':
                degraded = True
                parts.append(('\n\n' if parts else '') + data)
            elif kind == 'delta':
                parts.append(data)
        return dict(reply=''.join(parts), model=self.model, sources=self._sources(),
                    degraded=degraded, grounded=bool(self.documents))
