#!/usr/bin/env python3
"""
Tool to rename/move Python virtual environments or fix broken ones.

Usage:
    # Move a venv to a new location
    python rename_venv.py move /path/to/old/venv /path/to/new/venv

    # Fix a venv that was already moved (provide the old path it was created at)
    python rename_venv.py fix /path/to/current/venv --old-path /path/where/it/was/before
"""

import os
import re
import shutil
import stat
from pathlib import Path
from typing import Optional

import typer

app = typer.Typer(
    name="rename-venv",
    help="Rename/move Python virtual environments without reinstalling packages.",
)


def get_bin_dir(venv_path: Path) -> Path:
    """Get the bin directory (bin on Unix, Scripts on Windows)."""
    if (venv_path / "Scripts").exists():
        return venv_path / "Scripts"
    return venv_path / "bin"


def update_pyvenv_cfg(venv_path: Path, old_path: str, new_path: str) -> bool:
    """Update the pyvenv.cfg file with new paths."""
    cfg_file = venv_path / "pyvenv.cfg"
    if not cfg_file.exists():
        typer.echo(f"Warning: {cfg_file} not found", err=True)
        return False

    content = cfg_file.read_text()
    # The home key in pyvenv.cfg points to the Python installation, not the venv
    # But some tools might have stored the venv path, so we replace it if found
    new_content = content.replace(old_path, new_path)
    cfg_file.write_text(new_content)
    return True


def update_activate_scripts(venv_path: Path, old_path: str, new_path: str) -> int:
    """Update all activation scripts with the new path."""
    bin_dir = get_bin_dir(venv_path)
    if not bin_dir.exists():
        typer.echo(f"Warning: {bin_dir} not found", err=True)
        return 0

    activate_scripts = [
        "activate",
        "activate.csh",
        "activate.fish",
        "activate.ps1",
        "activate.bat",
        "activate_this.py",
        "Activate.ps1",
    ]

    updated = 0
    for script_name in activate_scripts:
        script_path = bin_dir / script_name
        if script_path.exists():
            try:
                content = script_path.read_text()
                if old_path in content:
                    new_content = content.replace(old_path, new_path)
                    script_path.write_text(new_content)
                    updated += 1
            except UnicodeDecodeError:
                # Binary file, skip
                pass

    return updated


def update_script_shebangs(venv_path: Path, old_path: str, new_path: str) -> int:
    """Update shebang lines in all scripts in the bin directory."""
    bin_dir = get_bin_dir(venv_path)
    if not bin_dir.exists():
        return 0

    updated = 0
    for script_path in bin_dir.iterdir():
        if script_path.is_file():
            try:
                content = script_path.read_bytes()
                # Check if it's a text file with a shebang
                if content.startswith(b"#!"):
                    try:
                        text_content = content.decode("utf-8")
                        if old_path in text_content:
                            new_content = text_content.replace(old_path, new_path)
                            script_path.write_text(new_content)
                            updated += 1
                    except UnicodeDecodeError:
                        # Binary file, skip
                        pass
            except PermissionError:
                typer.echo(f"Warning: Cannot read {script_path}", err=True)

    return updated


def detect_original_path(venv_path: Path) -> Optional[str]:
    """Try to detect the original path from activate script."""
    bin_dir = get_bin_dir(venv_path)
    activate_script = bin_dir / "activate"

    if not activate_script.exists():
        return None

    content = activate_script.read_text()

    # Look for the standard Unix assignment: export VIRTUAL_ENV=/path/to/venv
    # This appears in the 'else' branch, not the cygwin branch
    match = re.search(r'^\s*export VIRTUAL_ENV=([^\s\n]+)$', content, re.MULTILINE)
    if match:
        path = match.group(1)
        # Remove quotes if present
        path = path.strip('"\'')
        return path

    # Look for VIRTUAL_ENV="..." pattern (quoted)
    match = re.search(r'VIRTUAL_ENV=["\']([^"\']+)["\']', content)
    if match:
        return match.group(1)

    return None


def validate_venv(venv_path: Path) -> bool:
    """Check if the path looks like a valid venv."""
    bin_dir = get_bin_dir(venv_path)
    required_files = [
        venv_path / "pyvenv.cfg",
        bin_dir / "activate",
    ]
    return all(f.exists() for f in required_files)



@app.command()
def copy(
    source: Path = typer.Argument(..., help="Current path of the virtual environment"),
    destination: Path = typer.Argument(..., help="New path for the virtual environment"),
    force: bool = typer.Option(False, "--force", "-f", help="Overwrite destination if it exists"),
):
    """
    Move a virtual environment to a new location.

    This will physically move the venv directory and update all internal paths.
    """
    source = source.resolve()
    destination = destination.resolve()

    if not source.exists():
        typer.echo(f"Error: Source path does not exist: {source}", err=True)
        raise typer.Exit(1)

    if not validate_venv(source):
        typer.echo(f"Error: {source} does not appear to be a valid virtual environment", err=True)
        raise typer.Exit(1)

    if destination.exists():
        if force:
            typer.echo(f"Removing existing destination: {destination}")
            shutil.rmtree(destination)
        else:
            typer.echo(f"Error: Destination already exists: {destination}", err=True)
            typer.echo("Use --force to overwrite", err=True)
            raise typer.Exit(1)

    old_path = str(source)
    new_path = str(destination)

    typer.echo(f"Copying venv from {old_path} to {new_path}...")

    # Move the directory
    shutil.copytree(str(source), str(destination))

    # Update all paths
    typer.echo("Updating pyvenv.cfg...")
    update_pyvenv_cfg(destination, old_path, new_path)

    typer.echo("Updating activation scripts...")
    activate_count = update_activate_scripts(destination, old_path, new_path)
    typer.echo(f"  Updated {activate_count} activation script(s)")

    typer.echo("Updating script shebangs...")
    shebang_count = update_script_shebangs(destination, old_path, new_path)
    typer.echo(f"  Updated {shebang_count} script(s)")

    typer.echo(f"\nVirtual environment successfully moved to: {destination}")
    typer.echo(f"Activate with: source {destination / 'bin' / 'activate'}")


@app.command()
def move(
    source: Path = typer.Argument(..., help="Current path of the virtual environment"),
    destination: Path = typer.Argument(..., help="New path for the virtual environment"),
    force: bool = typer.Option(False, "--force", "-f", help="Overwrite destination if it exists"),
):
    """
    Move a virtual environment to a new location.

    This will physically move the venv directory and update all internal paths.
    """
    source = source.resolve()
    destination = destination.resolve()

    if not source.exists():
        typer.echo(f"Error: Source path does not exist: {source}", err=True)
        raise typer.Exit(1)

    if not validate_venv(source):
        typer.echo(f"Error: {source} does not appear to be a valid virtual environment", err=True)
        raise typer.Exit(1)

    if destination.exists():
        if force:
            typer.echo(f"Removing existing destination: {destination}")
            shutil.rmtree(destination)
        else:
            typer.echo(f"Error: Destination already exists: {destination}", err=True)
            typer.echo("Use --force to overwrite", err=True)
            raise typer.Exit(1)

    old_path = str(source)
    new_path = str(destination)

    typer.echo(f"Moving venv from {old_path} to {new_path}...")

    # Move the directory
    shutil.move(str(source), str(destination))

    # Update all paths
    typer.echo("Updating pyvenv.cfg...")
    update_pyvenv_cfg(destination, old_path, new_path)

    typer.echo("Updating activation scripts...")
    activate_count = update_activate_scripts(destination, old_path, new_path)
    typer.echo(f"  Updated {activate_count} activation script(s)")

    typer.echo("Updating script shebangs...")
    shebang_count = update_script_shebangs(destination, old_path, new_path)
    typer.echo(f"  Updated {shebang_count} script(s)")

    typer.echo(f"\nVirtual environment successfully moved to: {destination}")
    typer.echo(f"Activate with: source {destination / 'bin' / 'activate'}")


@app.command()
def fix(
    venv_path: Path = typer.Argument(..., help="Path to the broken virtual environment"),
    old_path: Optional[str] = typer.Option(
        None,
        "--old-path",
        "-o",
        help="Original path where the venv was created (auto-detected if not provided)",
    ),
):
    """
    Fix a virtual environment that was moved manually.

    This updates all internal paths to match the current location.
    If --old-path is not provided, the tool will try to auto-detect it.
    """
    venv_path = venv_path.resolve()

    if not venv_path.exists():
        typer.echo(f"Error: Path does not exist: {venv_path}", err=True)
        raise typer.Exit(1)

    if not validate_venv(venv_path):
        typer.echo(f"Error: {venv_path} does not appear to be a valid virtual environment", err=True)
        raise typer.Exit(1)

    new_path = str(venv_path)

    if old_path is None:
        typer.echo("Auto-detecting original path...")
        old_path = detect_original_path(venv_path)
        if old_path is None:
            typer.echo("Error: Could not auto-detect original path", err=True)
            typer.echo("Please provide it with --old-path", err=True)
            raise typer.Exit(1)
        typer.echo(f"  Detected: {old_path}")

    if old_path == new_path:
        typer.echo("Warning: Old path and new path are the same. Nothing to fix.", err=True)
        raise typer.Exit(0)

    typer.echo(f"Fixing venv paths...")
    typer.echo(f"  Old path: {old_path}")
    typer.echo(f"  New path: {new_path}")

    typer.echo("Updating pyvenv.cfg...")
    update_pyvenv_cfg(venv_path, old_path, new_path)

    typer.echo("Updating activation scripts...")
    activate_count = update_activate_scripts(venv_path, old_path, new_path)
    typer.echo(f"  Updated {activate_count} activation script(s)")

    typer.echo("Updating script shebangs...")
    shebang_count = update_script_shebangs(venv_path, old_path, new_path)
    typer.echo(f"  Updated {shebang_count} script(s)")

    typer.echo(f"\nVirtual environment fixed!")
    typer.echo(f"Activate with: source {venv_path / 'bin' / 'activate'}")


@app.command()
def check(
    venv_path: Path = typer.Argument(..., help="Path to the virtual environment to check"),
):
    """
    Check if a virtual environment has correct paths.

    Reports any mismatches between the current location and internal paths.
    """
    venv_path = venv_path.resolve()

    if not venv_path.exists():
        typer.echo(f"Error: Path does not exist: {venv_path}", err=True)
        raise typer.Exit(1)

    if not validate_venv(venv_path):
        typer.echo(f"Error: {venv_path} does not appear to be a valid virtual environment", err=True)
        raise typer.Exit(1)

    current_path = str(venv_path)
    stored_path = detect_original_path(venv_path)

    typer.echo(f"Virtual environment: {current_path}")
    typer.echo(f"Path in activate script: {stored_path}")

    if stored_path == current_path:
        typer.echo("\n[OK] Paths match - venv is correctly configured")
        raise typer.Exit(0)
    else:
        typer.echo("\n[BROKEN] Paths do not match!")
        typer.echo(f"Run: rename-venv fix {venv_path}")
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
