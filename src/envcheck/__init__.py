"""envcheck: validate .env files against a typed schema."""
from .core import (
    Schema, Rule, ValidationError, parse_env, parse_schema, validate,
)
__all__ = ["Schema", "Rule", "ValidationError", "parse_env", "parse_schema", "validate"]
__version__ = "0.1.0"
