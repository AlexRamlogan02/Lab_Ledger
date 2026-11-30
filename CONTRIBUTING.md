# Contributing

## Development setup

Use Python 3.10 or newer and install the development dependencies:

```bash
python -m pip install -e ".[dev]"
```

## Validation

Run the focused test suite before submitting changes:

```bash
python -m pytest
```

Keep examples synthetic and offline. Do not commit workspace state, credentials,
or real research data.
