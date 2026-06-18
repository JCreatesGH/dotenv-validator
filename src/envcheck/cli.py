"""Command-line entry point: `envcheck`."""
from __future__ import annotations
import argparse
import sys
from pathlib import Path
from .core import parse_env, parse_schema, validate, generate_template

GREEN, RED, DIM, RESET = "\033[32m", "\033[31m", "\033[2m", "\033[0m"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="envcheck", description="Validate a .env file against a schema.")
    parser.add_argument("env", nargs="?", default=".env", help="path to the .env file")
    parser.add_argument("-s", "--schema", default=".env.schema", help="path to the schema file")
    parser.add_argument("--strict", action="store_true", help="error on variables not in the schema")
    parser.add_argument("--init", action="store_true",
                        help="scaffold a .env from the schema (written to the env path)")
    parser.add_argument("-f", "--force", action="store_true",
                        help="with --init, overwrite an existing file")
    parser.add_argument("--no-color", action="store_true")
    args = parser.parse_args(argv)

    g, r, d, x = ("", "", "", "") if args.no_color else (GREEN, RED, DIM, RESET)

    env_path, schema_path = Path(args.env), Path(args.schema)

    if args.init:
        if not schema_path.exists():
            print(f"{r}✗ schema file not found: {schema_path}{x}")
            return 2
        if env_path.exists() and not args.force:
            print(f"{r}✗ {env_path} already exists (use --force to overwrite){x}")
            return 2
        schema = parse_schema(schema_path.read_text())
        env_path.write_text(generate_template(schema))
        print(f"{g}✓ wrote {env_path}{x} {d}({len(schema.names())} variables from {schema_path}){x}")
        return 0

    if not env_path.exists():
        print(f"{r}✗ env file not found: {env_path}{x}")
        return 2
    if not schema_path.exists():
        print(f"{r}✗ schema file not found: {schema_path}{x}")
        return 2

    env = parse_env(env_path.read_text())
    schema = parse_schema(schema_path.read_text())
    errors = validate(env, schema, strict=args.strict)

    if not errors:
        print(f"{g}✓ {env_path} is valid{x} {d}({len(schema.names())} variables checked){x}")
        return 0
    print(f"{r}✗ {len(errors)} problem(s) in {env_path}:{x}")
    for e in errors:
        print(f"  {r}•{x} {e}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
