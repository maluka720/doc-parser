from __future__ import annotations

from typing import Any

from .config import get_settings
from .rules import list_rule_names, resolve_rule_definition


def list_preset_names() -> list[str]:
    return list_rule_names(get_settings().rules_dir)


def resolve_preset(preset: str | None, doc_type_hint: str | None) -> tuple[str, dict[str, Any], str | None, list[dict[str, Any]]]:
    rule_definition = resolve_rule_definition(preset, doc_type_hint, get_settings().rules_dir)
    return (
        rule_definition.name,
        rule_definition.schema,
        rule_definition.instructions,
        [field_rule.to_prompt_dict() for field_rule in rule_definition.field_rules],
    )
