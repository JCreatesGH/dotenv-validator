from envcheck import parse_env, parse_schema, validate


def test_parse_env_handles_quotes_export_comments():
    env = parse_env('# comment\nexport A="hello world"\nB=42\n\nC=\'x\'\nBAD line\n')
    assert env == {"A": "hello world", "B": "42", "C": "x"}


def test_required_missing():
    schema = parse_schema("API_KEY: string\nPORT: port")
    errors = validate({"PORT": "8080"}, schema)
    assert errors == ["API_KEY: missing required variable"]


def test_type_checks():
    schema = parse_schema("PORT: port\nDEBUG: bool\nRATE: float\nN: int")
    env = {"PORT": "70000", "DEBUG": "maybe", "RATE": "abc", "N": "1.5"}
    errors = validate(env, schema)
    assert len(errors) == 4
    assert any("valid port" in e for e in errors)
    assert any("boolean" in e for e in errors)


def test_url_and_email():
    schema = parse_schema("HOOK: url\nFROM: email")
    assert validate({"HOOK": "https://ok.com/x", "FROM": "a@b.co"}, schema) == []
    bad = validate({"HOOK": "ftp://x", "FROM": "nope"}, schema)
    assert len(bad) == 2


def test_optional_and_default():
    schema = parse_schema("DEBUG: bool, optional, default=false")
    assert validate({}, schema) == []


def test_choices():
    schema = parse_schema("ENV: string, choices=[dev|staging|prod]")
    assert validate({"ENV": "prod"}, schema) == []
    assert validate({"ENV": "qa"}, schema)


def test_strict_mode_flags_extras():
    schema = parse_schema("A: string")
    errors = validate({"A": "x", "EXTRA": "y"}, schema, strict=True)
    assert errors == ["EXTRA: not defined in schema (strict mode)"]
