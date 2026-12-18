"""Allow ``python -m freight_quote_comparison``."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
