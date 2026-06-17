"""Core parsing and validation logic (no I/O, fully unit-testable)."""
from __future__ import annotations
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional

_TYPES = {"string", "int", "float", "bool", "url", "email", "port"}
_URL_RE = re.compile(r"^https?://[^\s/$.?#].[^\s]*$", re.IGNORECASE)
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_BOOL_TRUE = {"1", "true", "yes", "on"}
_BOOL_FALSE = {"0", "false", "no", "off"}


@dataclass
class Rule:
    name: str
    type: str = "string"
    required: bool = True
    default: Optional[str] = None
    choices: Optional[List[str]] = None
    pattern: Optional[str] = None
    min: Optional[float] = None
    max: Optional[float] = None


@dataclass
class Schema:
    rules: Dict[str, Rule] = field(default_factory=dict)

    def names(self) -> List[str]:
        return list(self.rules)


class ValidationError(Exception):
    def __init__(self, errors: List[str]) -> None:
        self.errors = errors
        super().__init__("\n".join(errors))


def parse_env(text: str) -> Dict[str, str]:
    """Parse KEY=VALUE lines, honoring quotes, `export`, and `#` comments."""
    out: Dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):]
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        else:
            # Strip an inline comment (whitespace + '#') from unquoted values, so
            # `PORT=8080 # main` parses to "8080". A '#' without leading space is kept.
            m = re.search(r"\s#", value)
            if m:
                value = value[: m.start()].rstrip()
        out[key] = value
    return out


def _split_spec(spec: str) -> List[str]:
    """Split a schema spec on top-level commas, ignoring commas inside ()/[]/{}.

    This keeps `choices=[dev,prod]` and `pattern=\\d{2,4}` as single tokens.
    """
    toks: List[str] = []
    buf: List[str] = []
    depth = 0
    for ch in spec:
        if ch in "([{":
            depth += 1
            buf.append(ch)
        elif ch in ")]}":
            depth = max(0, depth - 1)
            buf.append(ch)
        elif ch == "," and depth == 0:
            toks.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    toks.append("".join(buf))
    return [t.strip() for t in toks if t.strip()]


def parse_schema(text: str) -> Schema:
    """Schema lines: `NAME: type, modifiers`. e.g.
        PORT: port
        DEBUG: bool, optional, default=false
        ENV: string, choices=[dev, staging, prod]   # comma, pipe, or space separated
        WORKERS: int, min=1, max=64
        SLUG: string, pattern=[a-z][a-z0-9-]*
    """
    rules: Dict[str, Rule] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        name, _, spec = line.partition(":")
        name = name.strip()
        rule = Rule(name=name)
        for tok in _split_spec(spec):
            low = tok.lower()
            if low in _TYPES:
                rule.type = low
            elif low == "required":
                rule.required = True
            elif low == "optional":
                rule.required = False
            elif low.startswith("default="):
                rule.default = tok.split("=", 1)[1]
                rule.required = False
            elif low.startswith("choices="):
                inner = tok.split("=", 1)[1].strip().strip("[]")
                rule.choices = [c for c in re.split(r"[,\|\s]+", inner) if c]
            elif low.startswith("pattern="):
                rule.pattern = tok.split("=", 1)[1].strip()
            elif low.startswith("min="):
                try:
                    rule.min = float(tok.split("=", 1)[1])
                except ValueError:
                    pass
            elif low.startswith("max="):
                try:
                    rule.max = float(tok.split("=", 1)[1])
                except ValueError:
                    pass
        rules[name] = rule
    return Schema(rules)


def _check_type(value: str, type_: str) -> Optional[str]:
    if type_ == "int":
        if not re.fullmatch(r"-?\d+", value):
            return "must be an integer"
    elif type_ == "float":
        try:
            float(value)
        except ValueError:
            return "must be a float"
    elif type_ == "bool":
        if value.lower() not in _BOOL_TRUE | _BOOL_FALSE:
            return "must be a boolean (true/false/1/0/yes/no)"
    elif type_ == "port":
        if not re.fullmatch(r"\d+", value) or not (0 < int(value) <= 65535):
            return "must be a valid port (1-65535)"
    elif type_ == "url":
        if not _URL_RE.match(value):
            return "must be a valid http(s) URL"
    elif type_ == "email":
        if not _EMAIL_RE.match(value):
            return "must be a valid email address"
    return None


def validate(env: Dict[str, str], schema: Schema, strict: bool = False) -> List[str]:
    """Return a list of human-readable errors (empty == valid)."""
    errors: List[str] = []
    for name, rule in schema.rules.items():
        if name not in env or env[name] == "":
            if rule.required and rule.default is None:
                errors.append(f"{name}: missing required variable")
            continue
        value = env[name]
        type_err = _check_type(value, rule.type)
        if type_err:
            errors.append(f"{name}: {type_err} (got '{value}')")
        if rule.choices and value not in rule.choices:
            errors.append(f"{name}: must be one of {rule.choices} (got '{value}')")
        if not type_err and rule.type in ("int", "float", "port"):
            num = float(value)
            if rule.min is not None and num < rule.min:
                errors.append(f"{name}: must be >= {rule.min:g} (got '{value}')")
            if rule.max is not None and num > rule.max:
                errors.append(f"{name}: must be <= {rule.max:g} (got '{value}')")
        if rule.pattern is not None:
            try:
                if re.fullmatch(rule.pattern, value) is None:
                    errors.append(f"{name}: must match /{rule.pattern}/ (got '{value}')")
            except re.error:
                errors.append(f"{name}: invalid pattern in schema: /{rule.pattern}/")
    if strict:
        for key in env:
            if key not in schema.rules:
                errors.append(f"{key}: not defined in schema (strict mode)")
    return errors
