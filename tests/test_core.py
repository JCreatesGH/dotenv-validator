from envcheck import parse_env, parse_schema, validate, generate_template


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
