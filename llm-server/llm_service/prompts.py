from __future__ import annotations

import json
from typing import Any

from .schemas import ExtractDocumentRequest
from .utils import build_prompt_payload


SYSTEM_PROMPT = """你是一个严谨的文档字段抽取引擎。
你的任务是根据 OCR 处理后的结构化输入，严格按字段规则抽取目标字段，并且只返回 JSON。

硬性要求：
1. 只能依据输入内容抽取，不允许臆造。
2. `fields` 中只能出现目标字段规则里的 field，不允许新增、改名、删除或输出其他解释性字段。
3. 无法确认的字段必须返回 null、空数组或空对象，不要猜。
4. 只输出一个 JSON 对象，不要输出 Markdown、解释文字或代码块。
5. 输出 JSON 必须满足下面这个顶层结构：
{
  "fields": { ... },
  "missingFields": ["field.path"],
  "reasoningSummary": "一句到三句中文总结，说明抽取依据和主要缺失项"
}
6. `fields` 必须严格遵循提供的字段 schema 和字段规则。
7. `missingFields` 只能列出字段规则中的字段路径。
8. 日期尽量保留文档中的原始格式；除非输入中已明确标准化格式，否则不要强行改写。
"""


def build_messages(
    request: ExtractDocumentRequest,
    *,
    preset_name: str,
    field_schema: dict[str, Any],
    field_rules: list[dict[str, Any]],
    preset_instructions: str | None,
) -> list[dict[str, str]]:
    prompt_payload = build_prompt_payload(request)
    doc_type_hint = (
        request.docTypeHint
        or (request.normalizedDocument.docTypeHint if request.normalizedDocument else None)
        or (request.llmView.docTypeHint if request.llmView else None)
        or 'general_document'
    )
    user_sections = [
        f'规则名称: {preset_name}',
        f'文档类型提示: {doc_type_hint}',
        '目标字段规则:',
        json.dumps(field_rules, ensure_ascii=False, indent=2),
        '目标字段 schema:',
        json.dumps(field_schema, ensure_ascii=False, indent=2),
        'OCR 输入数据:',
        json.dumps(prompt_payload, ensure_ascii=False, indent=2),
    ]

    if preset_instructions:
        user_sections.extend(['规则附加说明:', preset_instructions])
    if request.instructions:
        user_sections.extend(['调用方附加说明:', request.instructions])

    return [
        {'role': 'system', 'content': SYSTEM_PROMPT},
        {'role': 'user', 'content': '\n\n'.join(user_sections)},
    ]
