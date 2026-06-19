"""Core parsing and validation logic (no I/O, fully unit-testable)."""
from __future__ import annotations
import json
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

_TYPES = {"string", "int", "float", "bool", "url", "email", "port",
          "json", "ipv4", "uuid", "duration"}
_URL_RE = re.compile(r"^https?://[^\s/$.?#].[^\s]*$", re.IGNORECASE)
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_UUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
_DURATION_RE = re.compile(r"^(?:\d+(?:ms|[smhd]))+$")   # 30s, 5m, 2h30m, 500ms, 1d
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


_VAR_REF = re.compile(r"(\\?)\$(?:\{([A-Za-z_]\w*)\}|([A-Za-z_]\w*))")


def _expand(value: str, values: Dict[str, str], _depth: int = 0) -> str:
    """Expand `$VAR` / `${VAR}` references from `values`. `\\$` is a literal `$`;
    an unknown reference is left untouched. Recursion is capped to break cycles."""
    if _depth > 25 or "$" not in value:
        return value

    def repl(m: "re.Match[str]") -> str:
        escaped, braced, bare = m.group(1), m.group(2), m.group(3)
        if escaped:                       # `\$NAME` -> literal `$NAME`
            return m.group(0)[1:]
        name = braced or bare
        if name in values:
            return _expand(values[name], values, _depth + 1)
        return m.group(0)                 # unknown ref: leave as-is
    return _VAR_REF.sub(repl, value)


def parse_env(text: str) -> Dict[str, str]:
    """Parse KEY=VALUE lines, honoring quotes, `export`, `#` comments, and
    `${VAR}` interpolation (single-quoted values are kept literal)."""
    out: Dict[str, str] = {}
    expandable: Dict[str, bool] = {}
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
        single_quoted = False
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            single_quoted = value[0] == "'"
            value = value[1:-1]
        else:
            # Strip an inline comment (whitespace + '#') from unquoted values, so
            # `PORT=8080 # main` parses to "8080". A '#' without leading space is kept.
            m = re.search(r"\s#", value)
            if m:
                value = value[: m.start()].rstrip()
        out[key] = value
        expandable[key] = not single_quoted   # single quotes => literal, no interpolation
    for key, exp in expandable.items():
        if exp:
            out[key] = _expand(out[key], out)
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
    elif type_ == "json":
        try:
            json.loads(value)
        except (ValueError, TypeError):
            return "must be valid JSON"
    elif type_ == "ipv4":
        parts = value.split(".")
        if len(parts) != 4 or not all(p.isdigit() and 0 <= int(p) <= 255 for p in parts):
            return "must be a valid IPv4 address"
    elif type_ == "uuid":
        if not _UUID_RE.match(value):
            return "must be a valid UUID"
    elif type_ == "duration":
        if not _DURATION_RE.match(value):
            return "must be a duration like 30s, 5m, or 2h30m"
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
        # For strings, min/max constrain the length.
        if rule.type == "string":
            n = len(value)
            if rule.min is not None and n < rule.min:
                errors.append(f"{name}: must be at least {int(rule.min)} characters (got {n})")
            if rule.max is not None and n > rule.max:
                errors.append(f"{name}: must be at most {int(rule.max)} characters (got {n})")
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


def _coerce(value: str, type_: str) -> Any:
    """Convert a validated string to its Python type for `load()`."""
    if type_ in ("int", "port"):
        return int(value)
    if type_ == "float":
        return float(value)
    if type_ == "bool":
        return value.lower() in _BOOL_TRUE
    if type_ == "json":
        return json.loads(value)
    return value   # string/url/email/ipv4/uuid/duration stay strings


def load(env: Dict[str, str], schema: Schema, strict: bool = False) -> Dict[str, Any]:
    """Validate, then return a dict of **typed** values (ints, floats, bools, parsed
    JSON) with defaults applied. Raises `ValidationError` if anything is invalid —
    so callers get config that's both checked and ready to use."""
    errors = validate(env, schema, strict)
    if errors:
        raise ValidationError(errors)
    out: Dict[str, Any] = {}
    for name, rule in schema.rules.items():
        raw = env.get(name, "")
        if raw == "":
            raw = rule.default
        out[name] = None if raw is None else _coerce(raw, rule.type)
    return out


_PLACEHOLDERS = {
    "string": "changeme", "int": "0", "float": "0.0", "bool": "false",
    "url": "https://example.com", "email": "user@example.com", "port": "8080",
    "json": "{}", "ipv4": "127.0.0.1", "duration": "30s",
    "uuid": "00000000-0000-0000-0000-000000000000",
}


def generate_template(schema: Schema, header: bool = True) -> str:
    """Render a `.env` scaffold from a schema: each variable preceded by a comment
    describing its type and constraints, with the default (or an illustrative
    placeholder) as the value. Round-trips: the output validates against `schema`."""
    lines: List[str] = []
    if header:
        lines += ["# Generated by `envcheck --init` from the schema.", ""]
    for name, rule in schema.rules.items():
        bits = [rule.type, "required" if rule.required else "optional"]
        if rule.choices:
            bits.append("choices: " + "|".join(rule.choices))
        if rule.min is not None:
            bits.append(f"min={rule.min:g}")
        if rule.max is not None:
            bits.append(f"max={rule.max:g}")
        if rule.pattern is not None:
            bits.append(f"pattern={rule.pattern}")
        if rule.default is not None:
            bits.append(f"default={rule.default}")
        lines.append(f"# {', '.join(bits)}")
        if rule.default is not None:
            value = rule.default
        elif rule.choices:
            value = rule.choices[0]
        else:
            value = _PLACEHOLDERS.get(rule.type, "")
            # ensure a string placeholder satisfies a min-length constraint
            if rule.type == "string" and rule.min is not None and len(value) < rule.min:
                value = "x" * int(rule.min)
        lines.append(f"{name}={value}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
