"""The kernel's ONE extension surface (owner ruling, 19 Dec 2026: an
agent's code is never edited to fit a new feature; a feature is a
plugin; the kernel stays closed).

A plugin is a package under blagent.plugins.<name> exposing
register(reg). It may add, and nothing else in the kernel knows about
a plugin:

    commands   CLI commands:      add_parser(ap), run(args) -> int
    formats    vault formats:     loader(path), compiler(path), sync(obj)
    gates      stage gates:       callable(vault_path) -> evidence dict

load() is idempotent and discovers every package in blagent.plugins.
The stage machine (engine/film_pipeline) already takes its check as a
callable, so a plugin's gate plugs in without touching the kernel.
"""
from __future__ import annotations

import importlib
import pkgutil
from typing import Any, Callable

REGISTRY: dict[str, Any] = {
    "commands": {}, "formats": {}, "gates": {}, "loaded": []}


def register_command(name: str, add_parser: Callable, run: Callable,
                     help: str = "") -> None:
    REGISTRY["commands"][name] = {"add_parser": add_parser, "run": run, "help": help}


def register_format(name: str, loader: Callable | None = None,
                    compiler: Callable | None = None,
                    sync: Callable | None = None,
                    outputs: Callable | None = None) -> None:
    REGISTRY["formats"][name] = {"loader": loader, "compiler": compiler,
                                 "sync": sync, "outputs": outputs}


def register_gate(stage: str, fn: Callable) -> None:
    REGISTRY["gates"][stage] = fn


def load(force: bool = False) -> list[str]:
    """Import every plugin package once; call its register()."""
    import blagent.plugins as pkg
    loaded = []
    for m in pkgutil.iter_modules(pkg.__path__):
        if m.name in REGISTRY["loaded"] and not force:
            continue
        try:
            mod = importlib.import_module(f"blagent.plugins.{m.name}")
        except ModuleNotFoundError as e:
            # a broken film-era plugin (missing sibling module) must not take
            # down the whole CLI: log and skip
            import sys as _sys
            print(f"plugin '{m.name}' skipped ({e.name})", file=_sys.stderr)
            continue
        if hasattr(mod, "register"):
            mod.register()
        REGISTRY["loaded"].append(m.name)
        loaded.append(m.name)
    return loaded
