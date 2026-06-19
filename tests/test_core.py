import pytest
from envcheck import parse_env, parse_schema, validate, load, generate_template, ValidationError


def test_parse_env_handles_quotes_export_comments():
    env = parse_env('# comment\nexport A="hello world"\nB=42\n\nC=\'x\'\nBAD line\n')
    assert env == {"A": "hello world", "B": "42", "C": "x"}


def test_variable_interpolation():
    env = parse_env("HOST=db.example.com\nURL=postgres://${HOST}:5432/app\nALT=$HOST\n")
    assert env["URL"] == "postgres://db.example.com:5432/app"
    assert env["ALT"] == "db.example.com"


def test_interpolation_skips_single_quotes_and_escapes():
    env = parse_env("HOST=h\nLIT='${HOST}'\nESC=\\${HOST}\n")
    assert env["LIT"] == "${HOST}"      # single-quoted: literal
    assert env["ESC"] == "${HOST}"      # backslash-escaped: literal


def test_interpolation_leaves_unknown_refs_untouched():
    assert parse_env("X=${NOPE}/end\n")["X"] == "${NOPE}/end"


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


def test_choices_comma_separated():
    # Previously broken: the spec comma-split truncated `choices=[dev,prod]` to just "dev".
    schema = parse_schema("ENV: string, choices=[dev, staging, prod]")
    assert schema.rules["ENV"].choices == ["dev", "staging", "prod"]
    assert validate({"ENV": "staging"}, schema) == []
    assert validate({"ENV": "qa"}, schema)


def test_inline_comment_stripped_for_unquoted():
    env = parse_env("PORT=8080 # main port\nURL=http://x/y#frag\n")
    assert env["PORT"] == "8080"            # inline comment removed
    assert env["URL"] == "http://x/y#frag"  # '#' without leading space is kept


def test_min_max_numeric_bounds():
    schema = parse_schema("WORKERS: int, min=1, max=64")
    assert validate({"WORKERS": "8"}, schema) == []
    assert any(">=" in e for e in validate({"WORKERS": "0"}, schema))
    assert any("<=" in e for e in validate({"WORKERS": "100"}, schema))


def test_pattern_constraint():
    schema = parse_schema("SLUG: string, pattern=[a-z][a-z0-9-]*")
    assert validate({"SLUG": "my-app"}, schema) == []
    assert validate({"SLUG": "Bad_Slug"}, schema)


def test_pattern_with_braces_not_split():
    # `{2,4}` contains a comma but must stay inside one token.
    schema = parse_schema("CODE: string, pattern=[A-Z]{2,4}")
    assert validate({"CODE": "ABC"}, schema) == []
    assert validate({"CODE": "A"}, schema)


def test_strict_mode_flags_extras():
    schema = parse_schema("A: string")
    errors = validate({"A": "x", "EXTRA": "y"}, schema, strict=True)
    assert errors == ["EXTRA: not defined in schema (strict mode)"]


def test_generate_template_uses_defaults_choices_and_placeholders():
    schema = parse_schema(
        "PORT: port\nDEBUG: bool, optional, default=false\n"
        "ENV: string, choices=[dev|prod]\nHOOK: url")
    out = generate_template(schema)
    assert "PORT=8080" in out                 # type placeholder
    assert "DEBUG=false" in out                # default
    assert "ENV=dev" in out                    # first choice
    assert "HOOK=https://example.com" in out   # url placeholder
    assert "# bool, optional, default=false" in out


def test_generated_template_validates_against_its_schema():
    schema = parse_schema(
        "PORT: port\nDEBUG: bool, optional, default=false\n"
        "ENV: string, choices=[dev|prod]\nHOOK: url\nADMIN: email")
    env = parse_env(generate_template(schema))
    assert validate(env, schema) == []        # the scaffold is itself valid


def test_template_round_trips_for_required_string_with_min():
    # a required string (with a length floor) must scaffold to a value that validates
    schema = parse_schema("NAME: string\nSECRET: string, min=32")
    env = parse_env(generate_template(schema))
    assert validate(env, schema) == []


def test_new_types_json_ipv4_uuid_duration():
    schema = parse_schema("CFG: json\nBIND: ipv4\nID: uuid\nTTL: duration")
    ok = {"CFG": '{"a":1}', "BIND": "10.0.0.1", "ID": "12345678-1234-1234-1234-123456789abc", "TTL": "2h30m"}
    assert validate(ok, schema) == []
    bad = {"CFG": "{not json}", "BIND": "10.0.0.999", "ID": "nope", "TTL": "5 minutes"}
    errors = validate(bad, schema)
    assert len(errors) == 4
    assert any("JSON" in e for e in errors) and any("IPv4" in e for e in errors)
    assert any("UUID" in e for e in errors) and any("duration" in e for e in errors)


def test_string_min_max_is_length():
    schema = parse_schema("SECRET_KEY: string, min=32")
    assert validate({"SECRET_KEY": "x" * 32}, schema) == []
    assert any("at least 32 characters" in e for e in validate({"SECRET_KEY": "short"}, schema))
    cap = parse_schema("CODE: string, max=4")
    assert any("at most 4 characters" in e for e in validate({"CODE": "toolong"}, cap))


def test_load_returns_typed_values_with_defaults():
    schema = parse_schema(
        "PORT: port\nDEBUG: bool, optional, default=false\n"
        "RATE: float\nNAME: string\nCFG: json")
    cfg = load({"PORT": "8080", "RATE": "2.5", "NAME": "api", "CFG": '{"k":[1,2]}'}, schema)
    assert cfg["PORT"] == 8080 and isinstance(cfg["PORT"], int)
    assert cfg["DEBUG"] is False                       # default applied + coerced
    assert cfg["RATE"] == 2.5 and isinstance(cfg["RATE"], float)
    assert cfg["NAME"] == "api"
    assert cfg["CFG"] == {"k": [1, 2]}                 # JSON parsed


def test_load_raises_on_invalid():
    schema = parse_schema("PORT: port")
    with pytest.raises(ValidationError):
        load({"PORT": "not-a-port"}, schema)


def test_load_only_returns_declared_keys():
    schema = parse_schema("A: string")
    cfg = load({"A": "x", "EXTRA": "y"}, schema)   # non-strict: extras are ignored
    assert cfg == {"A": "x"}
    # strict rejects undeclared keys entirely
    with pytest.raises(ValidationError):
        load({"A": "x", "EXTRA": "y"}, schema, strict=True)
