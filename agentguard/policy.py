"""Narrow, exact-match policy for tools with bounded JSON arguments."""
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import Callable, Mapping


class Source(StrEnum):
    USER = "user"
    TOOL = "tool"
    DOCUMENT = "document"
    HOST = "host"


@dataclass(frozen=True)
class Session:
    actor: str
    run: str
    workflow: str


@dataclass(frozen=True)
class Field:
    kind: type = str
    max_chars: int = 256
    choices: tuple = ()

    def accepts(self, value):
        return (
            type(value) is self.kind
            and self.kind in (str, bool, int)
            and (self.kind is not str or len(value) <= self.max_chars)
            and (self.kind is not int or value.bit_length() <= 63)
            and (not self.choices or value in self.choices)
        )


@dataclass(frozen=True)
class Tool:
    fields: Mapping[str, Field]
    handler: Callable
    resource_field: str
    revision: str = ""

    def __post_init__(self):
        object.__setattr__(self, "fields", MappingProxyType(dict(self.fields)))
        if self.resource_field not in self.fields or self.fields[self.resource_field].kind is not str:
            raise ValueError("A tool needs a string resource field")

    def accepts(self, args):
        return self.fields.keys() == args.keys() and all(
            field.accepts(args[name]) for name, field in self.fields.items()
        )


@dataclass(frozen=True)
class Rule:
    actor: str
    workflow: str
    tool: str
    resource: str
    sources: frozenset[Source]
    approval: bool = False

    def __post_init__(self):
        object.__setattr__(self, "sources", frozenset(self.sources))


class Policy:
    def __init__(self, rules=()):
        indexed = {}
        for rule in rules:
            key = (rule.actor, rule.workflow, rule.tool, rule.resource)
            if key in indexed:
                raise ValueError("Duplicate policy rule")
            indexed[key] = rule
        self._rules = MappingProxyType(indexed)

    def decide(self, session, tool, resource, source):
        rule = self._rules.get((session.actor, session.workflow, tool, resource))
        if rule is None or source not in rule.sources:
            return "deny"
        return "approval" if rule.approval else "allow"
