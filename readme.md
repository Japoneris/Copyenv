# Rename or Move Virtual Environments

This tool will help you to rename/move python virtual environment.
If you already moved your venv and is broken, this tool will help you fix the dependencies.

This is helpful when you have:

- a large set of heavy libraries (for instance, `transformers` lib + extra, with only cpu support, I have a venv of approx`1.5GB`, )
- Low network connectivity (copy an existing env)

## Installation

```bash
pip install typer
# Or install the package
pip install -e .
```

## Usage

### Move a venv to a new location

```bash
python rename_venv.py move /path/to/old/venv /path/to/new/venv
# Or if installed:
rename-venv move /path/to/old/venv /path/to/new/venv
```

### Fix a broken venv (already moved manually)

```bash
# Auto-detect original path
python rename_venv.py fix /path/to/current/venv

# Or specify the original path manually
python rename_venv.py fix /path/to/current/venv --old-path /original/path
```

### Check if a venv is correctly configured

```bash
python rename_venv.py check /path/to/venv
```

## What it does

When you create a Python venv, absolute paths are hardcoded in several files:

- `pyvenv.cfg` - configuration file
- `bin/activate` (and variants) - contains `VIRTUAL_ENV` variable
- Scripts in `bin/` - have shebang lines like `#!/path/to/venv/bin/python`

This tool updates all these paths when moving or fixing a venv.


# TODO

This tool has mostly been vibecoded.
First functionnality (`move`) is functional.

The rest needs to be checked and refined.