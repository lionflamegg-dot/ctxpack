# Contributing to ctxpack

Thank you for considering contributing to `ctxpack`!

## Development Setup

```bash
git clone https://github.com/lionflamegg-dot/ctxpack.git
cd ctxpack
python -m pip install -e .
```

## Running Tests

`ctxpack` uses Python's built-in `unittest` module so tests run with zero external dependencies:

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

## Pull Request Guidelines

- Keep runtime dependencies at zero (standard library only).
- Add unit tests for any new feature, secret pattern, or bug fix.
- Ensure all tests pass on Python 3.10+.
- Never include real credentials or API keys in test fixtures; use synthetic dummy strings.
