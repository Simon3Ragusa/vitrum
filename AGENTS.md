# Repository Guidelines

## Project Structure

- `vitrum.py` records Python seeds from source snapshots and retains run metadata, logs, and outputs.
- `vitrum_cli.py` defines the `vit` command and reads saved runs. `pyproject.toml` defines the setuptools build and CLI entry point.
- `README.md` documents installation and a complete example. In an initialized experiment directory, each scope keeps editable seeds in `src/` and records under `runs/`.

## Development and Testing

Use Python 3.12 or newer in a virtual environment. Run `python -m pip install .` to install the local distribution and `vit --help` to check the entry point. For a quick source-tree check, run `python -m vitrum_cli --help`. Use Git for source comparisons.

Smoke-test changes in a scratch experiment directory. Follow the README example, record two runs with different inputs, then check `vit list`, `vit show`, and both diff modes. For runner changes, also verify that a seed exiting with a nonzero status leaves its log and any partial outputs. For reader changes, check historical records with missing optional files.

## Coding Style

Use four spaces for indentation, `snake_case` for functions and variables, and a leading underscore for private helpers. Follow existing standard-library patterns, including `pathlib.Path` for filesystem paths. When changing the on-disk format, check the writer and readers against older records.

## Commits and Pull Requests

Use a short, imperative commit subject. Describe the behavior change, list the checks you ran, and link related issues. Include sample terminal output for CLI changes and explain any impact on saved runs. Keep local run data and credentials out of commits.
