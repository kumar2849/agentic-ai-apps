# Contributing

This repo grows one working project at a time. A project is merged when it meets the standard below. CI checks the
parts that a machine can check; review checks the rest.

## The project standard

1. **It runs.**
   - `pip install -e ".[dev]"` works from a clean venv.
   - The main command does what the README says, on the platforms the catalogue lists.
2. **It is tested offline.**
   - `pytest` passes with no GPU, no network and no desktop.
   - Put the platform behind small interfaces (a screen, a model, an executor) and test against fakes. See
     DeskPilot's `testing.py`.
   - Import platform libraries lazily, inside the function that needs them.
3. **It shows a real run.** The README opens with a command and its real output. No mock-ups and no "coming soon".
4. **It is measured.** Give latency, accuracy or cost, together with the hardware, the model and the command that
   reproduces the numbers.
5. **It teaches.**
   - `BUILD_IT_YOURSELF.md` rebuilds the project step by step.
   - Each step covers why the piece exists, the smallest version worth writing, and a check.
   - Comments explain why, not what.
6. **It is honest.** The README has a Limits section.
7. **It is safe by default.**
   - Anything that acts on a machine or an account confirms risky actions and can be stopped by the user.
   - Secrets come from `.env`, which is never committed. `.env.example` lists every variable.
8. **It is model-agnostic.**
   - It works with a free local model through Ollama, and with any OpenAI-compatible endpoint, through three
     variables: base URL, model and key.
   - Vendor SDKs are optional extras, never a hard dependency.

## Adding a project

```bash
python scripts/new_project.py <category> <id> --title "Title" --summary "One line on what it does"
```

This creates `projects/<category>/<id>/` from `templates/project/`, adds it to `catalog.toml`, and regenerates the
README table. Replace every `TEMPLATE:` line, then check the project:

```bash
python scripts/catalog.py --check
cd projects/<category>/<id> && pytest && ruff check src tests
```

## Code style

- Python 3.10 or later, with type hints on public functions.
- Lint with `ruff`, line length 120.
- Use a `src/` layout, with one package per project.
- Keep each module small and give it one job. A reader should find the core idea of a project in one or two
  files.
