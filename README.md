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
SECRET_KEY: string, pattern=.{32,}
DEBUG: bool, optional, default=false
LOG_LEVEL: string, choices=[debug, info, warn, error]
WORKERS: int, optional, default=4, min=1, max=64
ADMIN_EMAIL: email
```

Run it:

```bash
envcheck .env                 # validate ./.env against ./.env.schema
envcheck .env -s prod.schema  # custom schema
envcheck .env --strict        # also fail on undeclared variables
envcheck .env --init          # scaffold a .env from the schema (won't clobber; --force to overwrite)
```

`--init` writes a ready-to-edit `.env` straight from the schema — each variable preceded by a comment describing its type and constraints, filled with its default (or an illustrative placeholder). It's the fastest way to answer "what does this project need configured?":

```bash
$ envcheck .env --init
✓ wrote .env (6 variables from .env.schema)
# →  # bool, optional, default=false
#    DEBUG=false
```

Exit code is `0` on success and `1` on validation failure, so it drops straight into CI:

```yaml
- run: pip install envcheck-cli && envcheck .env --strict
```

## Supported types

`string` · `int` · `float` · `bool` · `port` · `url` · `email` · `json` · `ipv4` · `uuid` · `duration` (`30s`, `5m`, `2h30m`)

Modifiers:

| Modifier | Applies to | Example |
|----------|-----------|---------|
| `required` (default) / `optional` | any | `LOG_LEVEL: string, optional` |
| `default=<value>` | any (implies optional) | `DEBUG: bool, default=false` |
| `choices=[…]` | any — comma, pipe, or space separated | `ENV: string, choices=[dev, prod]` |
| `min=` / `max=` | `int` `float` `port` (value); `string` (length) | `WORKERS: int, min=1, max=64` · `SECRET_KEY: string, min=32` |
| `pattern=<regex>` | `string` (full match) | `SLUG: string, pattern=[a-z][a-z0-9-]*` |

`.env` parsing honors `export`, quotes, full-line `#` comments, inline ` # comments` on unquoted values, and **`${VAR}` / `$VAR` interpolation** (single-quoted values stay literal, `\$` escapes, unknown refs are left untouched):

```
HOST=db.internal
DATABASE_URL=postgres://${HOST}:5432/app   # → postgres://db.internal:5432/app
```

## Use as a library

```python
from envcheck import parse_env, parse_schema, validate, load, generate_template

schema = parse_schema(open(".env.schema").read())
env = parse_env(open(".env").read())

errors = validate(env, schema)        # list of human-readable errors ([] == valid)
assert not errors

# …or go one better: validate AND get typed, ready-to-use config
cfg = load(env, schema)               # raises ValidationError if anything is wrong
cfg["PORT"]      # -> 8080   (int, not "8080")
cfg["DEBUG"]     # -> False  (bool, default applied)
cfg["FEATURES"]  # -> {...}  (json type, parsed)

open(".env", "w").write(generate_template(schema))   # scaffold a fresh .env
```

`load()` turns envcheck into a one-call config loader: ints/floats/ports become numbers, bools
become real booleans, `json` values are parsed, and defaults are filled in — so the rest of your
app never re-parses environment strings.

## Development

```bash
pip install -e .[dev] && python -m pytest -q   # 27 tests
```

## License

MIT
