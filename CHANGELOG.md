# Changelog

All notable changes are documented here, following
[Keep a Changelog](https://keepachangelog.com/) and [SemVer](https://semver.org/).

## [0.3.0]

### Added
- **`load(env, schema)`** — validate *and* return typed, ready-to-use config: ints/floats/ports
  as numbers, bools as real booleans, `json` parsed, defaults applied. Raises `ValidationError`
  on any problem. Turns envcheck from a validator into a one-call config loader.
- **New types**: `json`, `ipv4`, `uuid`, and `duration` (`30s`, `5m`, `2h30m`).
- `min`/`max` now also constrain **string length** (e.g. `SECRET_KEY: string, min=32`).

### Fixed
- `--init` / `generate_template` now round-trips for a required `string` (and string
  `min=`): the placeholder is a non-empty value of sufficient length, so the scaffold
  validates against its own schema as documented.

## [0.2.0]

### Added
- `${VAR}` / `$VAR` interpolation in `.env` parsing — references to same-file
  values are expanded (single-quoted stays literal, `\$` escapes, unknown
  references are left untouched, cycles are capped).
- Schema-driven scaffolding: `generate_template(schema)` and the `envcheck
  --init` CLI mode write a ready-to-edit `.env` from the schema (refusing to
  clobber without `--force`).

## [0.1.0]

### Added
- Validate a `.env` against a typed schema: `string`/`int`/`float`/`bool`/`url`/
  `email`/`port`, with `required`/`optional`/`default`/`choices`/`min`/`max`/
  `pattern` modifiers, strict mode, and an `envcheck` CLI.
