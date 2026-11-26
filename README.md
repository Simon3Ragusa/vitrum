# Vitrum

Vitrum runs ordinary Python experiment scripts and saves the source, logs, and outputs for each run. Compare archived runs with a Git diff to see what changed in the code or settings.

## Install

Use Python 3.12 or newer in a virtual environment. From the repository root:

```sh
python -m pip install .
vit --help
```

Git is required for source diffs.

## Run an experiment

Create or choose an experiment directory and run `vit init` inside it. Create a scope called `multiplication` with these two files:

```text
vitrum.toml
multiplication/
  src/
    config.toml
    multiply.py
```

In `multiplication/src/config.toml`:

```toml
a = 4
b = 5
```

In `multiplication/src/multiply.py`:

```python
import json
import tomllib
from pathlib import Path

config = tomllib.loads(Path("config.toml").read_text(encoding="utf-8"))
product = config["a"] * config["b"]
print(product)

outputs = Path("outputs")
outputs.mkdir(exist_ok=True)
(outputs / "results.json").write_text(
    json.dumps({"product": product}), encoding="utf-8"
)
```

From the experiment directory:

```sh
vit run multiplication/src/multiply.py
vit list
vit show multiplication/RUN_ID
```

Replace `RUN_ID` with an ID printed by Vitrum. Edit a setting or the script, run it again, and compare the two runs:

```sh
vit diff multiplication/FIRST_RUN_ID multiplication/SECOND_RUN_ID
vit diff --results multiplication/FIRST_RUN_ID multiplication/SECOND_RUN_ID
```

Pass script arguments after the seed path. Both diff modes return 0 for equal inputs and 1 when differences are found.

## What gets saved

Each run lives under `<scope>/runs/<run-id>/`.

| Path | Contents |
| --- | --- |
| `src/` | Archived source, including `config.toml` when present |
| `status.json` | Command, timing, run state, and exit code when available |
| `run.log` | Combined stdout and stderr |
| `outputs/` | Files the seed writes to its working directory's `outputs/`, including partial outputs on failure |

Vitrum runs the script from a temporary copy of `src/`. Open `config.toml` relative to that directory and pass external data paths as absolute arguments. Putting `results.json` in `outputs/` is optional. Use it for comparable metrics or settings chosen at runtime.

Keep credentials and private data out of source, arguments, logs, and outputs you intend to share. Run only scripts you trust. Vitrum launches them with your user permissions.
