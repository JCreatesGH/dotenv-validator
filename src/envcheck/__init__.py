"""envcheck: validate .env files against a typed schema."""
from .core import (
    Schema, Rule, ValidationError, parse_env, parse_schema, validate, load, generate_template,
)
__all__ = ["Schema", "Rule", "ValidationError", "parse_env", "parse_schema", "validate",
           "load", "generate_template"]
__version__ = "0.3.0"
