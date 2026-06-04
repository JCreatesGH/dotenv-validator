# envcheck (dotenv-validator)

[![CI](https://github.com/JCreatesGH/dotenv-validator/actions/workflows/ci.yml/badge.svg)](https://github.com/JCreatesGH/dotenv-validator/actions)
[![PyPI](https://img.shields.io/badge/pypi-envcheck--cli-blue)](https://pypi.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

Catch broken environment configuration **before** your app boots. `envcheck` validates a `.env` file against a small, typed schema — perfect for CI and pre-commit. Zero dependencies.

![screenshot](assets/screenshot.png)

## Install

```bash
pip install envcheck-cli
```

## Quick start

Create a `.env.schema`:

```
DATABASE_URL: url
PORT: port
SECRET_KEY: string
DEBUG: bool, optional, default=false
LOG_LEVEL: string, choices=[debug|info|warn|error]
ADMIN_EMAIL: email
```

Run it:

```bash
envcheck .env                 # validate ./.env against ./.env.schema
envcheck .env -s prod.schema  # custom schema
envcheck .env --strict        # also fail on undeclared variables
```

Exit code is `0` on success and `1` on validation failure, so it drops straight into CI:

```yaml
- run: pip install envcheck-cli && envcheck .env --strict
```

## Supported types

`string` · `int` · `float` · `bool` · `port` · `url` · `email`

Modifiers: `required` (default), `optional`, `default=<value>`, `choices=[a|b|c]`.

## Use as a library

```python
from envcheck import parse_env, parse_schema, validate

errors = validate(parse_env(open(".env").read()),
                  parse_schema(open(".env.schema").read()))
assert not errors
```

## Development

```bash
python -m pytest -q   # 9 tests
```

## License

MIT
