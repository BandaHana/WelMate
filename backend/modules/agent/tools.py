"""Read-only tools available to the conversation agent."""
from decimal import Decimal, DecimalException

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, ValidationError
from sqlalchemy.exc import SQLAlchemyError


class KnowledgeSearch(BaseModel):
    """用关键词补查本地理财知识库，获取带引用编号的资料。"""

    model_config = ConfigDict(extra='forbid', strict=True, str_strip_whitespace=True)
    query: str = Field(min_length=1, max_length=200, description='理财概念或简短检索词')


class CompoundGrowth(BaseModel):
    """测算固定年利率、每年复利一次的期末金额及收益，不考虑追加投入、费用和税。"""

    model_config = ConfigDict(extra='forbid', strict=True)
    principal: FiniteFloat = Field(ge=0, description='一次性投入的本金')
    annual_rate_percent: FiniteFloat = Field(ge=-100, description='年利率百分数，例如 3% 填 3')
    years: int = Field(ge=0, description='完整的计息年数')


_INPUTS = {'search_knowledge': KnowledgeSearch, 'calculate_compound_growth': CompoundGrowth}
TOOL_SCHEMAS = [
    {
        'type': 'function',
        'function': {'name': name, 'description': schema.__doc__, 'parameters': schema.model_json_schema()},
    }
    for name, schema in _INPUTS.items()
]


def run_tool(name, raw_arguments, search_knowledge):
    schema = _INPUTS.get(name)
    if schema is None:
        return {'error': '该工具不可用。'}
    if not isinstance(raw_arguments, str) or len(raw_arguments) > 2048:
        return {'error': '工具需要有效的 JSON 参数，长度不能超过 2048 字符。'}
    try:
        arguments = schema.model_validate_json(raw_arguments)
    except ValidationError:
        return {'error': '工具参数无效，请检查所需字段和数值范围。'}

    if isinstance(arguments, KnowledgeSearch):
        try:
            return {'documents': search_knowledge(arguments.query)}
        except SQLAlchemyError:
            return {'error': '本地知识库暂时无法补查。'}

    principal = Decimal(str(arguments.principal))
    annual_rate = Decimal(str(arguments.annual_rate_percent)) / 100
    try:
        ending_balance = principal
        if arguments.years and principal:
            ending_balance *= (1 + annual_rate) ** arguments.years
        return {
            'ending_balance': str(round(ending_balance, 2)),
            'gain': str(round(ending_balance - principal, 2)),
            'assumptions': '固定年利率，每年复利一次，无追加投入、费用和税。',
        }
    except DecimalException:
        return {'error': '测算结果超出可处理范围。'}
