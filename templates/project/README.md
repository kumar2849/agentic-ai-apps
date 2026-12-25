# {{title}}

{{summary}}

TEMPLATE: one paragraph on what it does, for whom, and what is new about it. Then a real run: the command and its
real output. No mock-ups, no "coming soon".

## Why it is built this way

TEMPLATE: the two to four ideas that make this project work, each with what it fixes and the file where it lives.

## How it works

TEMPLATE: a mermaid diagram of the main loop or pipeline, then numbered steps in plain words.

## Quick start

```bash
cd projects/{{category}}/{{id}}
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env
python -m {{package}} --help
```

## Measured

TEMPLATE: the numbers you measured (latency, accuracy, cost), on what hardware and model, and the command that
reproduces them.

## Limits

TEMPLATE: what does not work yet, honestly.

## Build it yourself

[BUILD_IT_YOURSELF.md](BUILD_IT_YOURSELF.md) rebuilds this project step by step.

## License

Apache-2.0
