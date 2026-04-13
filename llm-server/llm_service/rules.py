from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from .exceptions import ConfigurationError, ValidationError

_COMMENT_PATTERN = re.compile(r'//.*?$|/\*.*?\*/', re.MULTILINE | re.DOTALL)
_KEY_PATTERN = re.compile(r'([\{,]\s*)([A-Za-z_][A-Za-z0-9_]*)(\s*:)')
_TRAILING_COMMA_PATTERN = re.compile(r',(?=\s*[}\]])')


@dataclass(frozen=True)
class FieldRule:
    field: str
    label: str
    alias: tuple[str, ...]
    type: str = 'string'

    def to_prompt_dict(self) -> dict[str, Any]:
        return {
            'field': self.field,
            'label': self.label,
            'alias': list(self.alias),
            'type': self.type,
        }


@dataclass(frozen=True)
class RuleDefinition:
    name: str
    field_rules: tuple[FieldRule, ...]
    schema: dict[str, Any]
    instructions: str
    aliases: tuple[str, ...]


def list_rule_names(rules_dir: Path) -> list[str]:
    return sorted(load_rule_definitions(str(rules_dir)).keys())


def resolve_rule_definition(requested_rule: str | None, doc_type_hint: str | None, rules_dir: Path) -> RuleDefinition:
    definitions = load_rule_definitions(str(rules_dir))
    if not definitions:
        raise ConfigurationError(f'No rule files were found in {rules_dir}.')

    requested = (requested_rule or '').strip()
    if requested and requested.lower() != 'auto':
        match = _match_rule_name(requested, definitions)
        if match is None:
            raise ValidationError(f'No extraction rule matched preset `{requested}`.')
        return definitions[match]

    hinted = (doc_type_hint or '').strip()
    if hinted:
        match = _match_rule_name(hinted, definitions)
        if match is not None:
            return definitions[match]

    raise ValidationError(
        'No extraction rule matched the current document type hint.',
        detail={'docTypeHint': doc_type_hint, 'availableRules': sorted(definitions.keys())},
    )


@lru_cache(maxsize=4)
def load_rule_definitions(rules_dir_value: str) -> dict[str, RuleDefinition]:
    rules_dir = Path(rules_dir_value)
    if not rules_dir.exists():
        raise ConfigurationError(f'LLM rules directory does not exist: {rules_dir}')

    definitions: dict[str, RuleDefinition] = {}
    for rule_file in sorted(rules_dir.glob('*.ts')):
        definition = _parse_rule_file(rule_file)
        definitions[definition.name] = definition
    return definitions


def _parse_rule_file(rule_file: Path) -> RuleDefinition:
    raw_text = rule_file.read_text(encoding='utf-8')
    array_literal = _extract_first_array_literal(raw_text)
    normalized = _normalize_js_like_json(array_literal)
    try:
        parsed = json.loads(normalized)
    except json.JSONDecodeError as exc:
        raise ValidationError(f'Failed to parse rule file: {rule_file.name}', detail=str(exc)) from exc

    if not isinstance(parsed, list) or not parsed:
        raise ValidationError(f'Rule file {rule_file.name} must contain a non-empty field list.')

    field_rules: list[FieldRule] = []
    for index, item in enumerate(parsed, start=1):
        if not isinstance(item, dict):
            raise ValidationError(f'Rule item #{index} in {rule_file.name} must be an object.')
        field_name = str(item.get('field') or '').strip()
        label = str(item.get('label') or field_name).strip()
        if not field_name:
            raise ValidationError(f'Rule item #{index} in {rule_file.name} is missing `field`.')
        raw_alias = item.get('alias') or []
        aliases = tuple(str(alias).strip() for alias in raw_alias if str(alias).strip())
        field_type = str(item.get('type') or 'string').strip().lower()
        field_rules.append(FieldRule(field=field_name, label=label, alias=aliases, type=field_type))

    rule_name = rule_file.stem.strip()
    schema = _build_schema(field_rules)
    instructions = '严格按照字段规则返回 fields，只能使用规则中的 field 名称；无法确认时返回 null。'
    aliases = _build_rule_aliases(rule_name)
    return RuleDefinition(
        name=rule_name,
        field_rules=tuple(field_rules),
        schema=schema,
        instructions=instructions,
        aliases=aliases,
    )


def _extract_first_array_literal(text: str) -> str:
    start = text.find('[')
    if start == -1:
        raise ValidationError('Rule file does not contain a field array literal.')

    depth = 0
    in_string = False
    escape = False
    quote_char = ''
    for index in range(start, len(text)):
        char = text[index]
        if in_string:
            if escape:
                escape = False
            elif char == '\\':
                escape = True
            elif char == quote_char:
                in_string = False
            continue
        if char in {'"', "'"}:
            in_string = True
            quote_char = char
            continue
        if char == '[':
            depth += 1
        elif char == ']':
            depth -= 1
            if depth == 0:
                return text[start : index + 1]

    raise ValidationError('Rule file contains an unterminated field array literal.')


def _normalize_js_like_json(text: str) -> str:
    without_comments = _COMMENT_PATTERN.sub('', text)
    quoted_keys = _KEY_PATTERN.sub(r'\1"\2"\3', without_comments)
    no_trailing_commas = _TRAILING_COMMA_PATTERN.sub('', quoted_keys)
    return no_trailing_commas


def _build_schema(field_rules: list[FieldRule]) -> dict[str, Any]:
    schema: dict[str, Any] = {'type': 'object', 'properties': {}}
    for field_rule in field_rules:
        target = schema['properties']
        segments = [segment.strip() for segment in field_rule.field.split('.') if segment.strip()]
        if not segments:
            continue
        for segment in segments[:-1]:
            current = target.get(segment)
            if not isinstance(current, dict):
                current = {'type': 'object', 'properties': {}}
                target[segment] = current
            current_properties = current.setdefault('properties', {})
            if not isinstance(current_properties, dict):
                current['properties'] = {}
                current_properties = current['properties']
            target = current_properties
        target[segments[-1]] = _build_leaf_schema(field_rule)
    return schema


def _build_leaf_schema(field_rule: FieldRule) -> dict[str, Any]:
    description_parts = [field_rule.label]
    if field_rule.alias:
        description_parts.append(f'可参考别名: {", ".join(field_rule.alias)}')
    description = '；'.join(description_parts)

    if field_rule.type == 'number':
        return {'type': ['number', 'null'], 'description': description}
    if field_rule.type == 'integer':
        return {'type': ['integer', 'null'], 'description': description}
    if field_rule.type == 'boolean':
        return {'type': ['boolean', 'null'], 'description': description}
    return {'type': ['string', 'null'], 'description': description}


def _build_rule_aliases(rule_name: str) -> tuple[str, ...]:
    normalized_name = _normalize_token(rule_name)
    aliases = {rule_name, normalized_name}
    if normalized_name:
        aliases.add(f'{normalized_name}specification')
        aliases.add(f'{normalized_name}document')
    return tuple(sorted(alias for alias in aliases if alias))


def _match_rule_name(candidate: str, definitions: dict[str, RuleDefinition]) -> str | None:
    normalized_candidate = _normalize_token(candidate)
    if not normalized_candidate:
        return None

    direct_matches: list[str] = []
    fuzzy_matches: list[str] = []
    for name, definition in definitions.items():
        normalized_name = _normalize_token(name)
        normalized_aliases = {_normalize_token(alias) for alias in definition.aliases}
        if normalized_candidate == normalized_name or normalized_candidate in normalized_aliases:
            direct_matches.append(name)
            continue
        if normalized_name and (normalized_name in normalized_candidate or normalized_candidate in normalized_name):
            fuzzy_matches.append(name)

    if direct_matches:
        return sorted(direct_matches, key=len, reverse=True)[0]
    if fuzzy_matches:
        return sorted(fuzzy_matches, key=len, reverse=True)[0]
    return None


def _normalize_token(value: str) -> str:
    return ''.join(char.lower() for char in value if char.isalnum())
