# Changelog

All notable changes are documented here, following
[Keep a Changelog](https://keepachangelog.com/) and [SemVer](https://semver.org/).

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
