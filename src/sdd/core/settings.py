"""Every tunable lives in config/. Code reads it here and nowhere else."""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

import yaml

# A source checkout finds config/ next to src/; an installed package (the Docker image) sets SDD_ROOT.
ROOT = Path(os.environ.get("SDD_ROOT") or Path(__file__).resolve().parents[3])
CONFIG = ROOT / "config"


def load_yaml(name: str) -> dict[str, Any]:
    return yaml.safe_load((CONFIG / name).read_text())


@dataclass(frozen=True)
class Settings:
    world: dict[str, Any]
    models: dict[str, dict[str, Any]]
    engine: dict[str, Any]
    agent_changes: list[dict[str, Any]]
    rulebook: str


@cache
def settings() -> Settings:
    return Settings(
        world=load_yaml("world.yaml"),
        models=load_yaml("models.yaml")["models"],
        engine=load_yaml("engine.yaml"),
        agent_changes=load_yaml("agent_changes.yaml")["changes"],
        rulebook=(CONFIG / "rulebook.md").read_text(),
    )


def config_hash() -> str:
    h = hashlib.sha256()
    for p in sorted(CONFIG.rglob("*")):
        if p.is_file():
            h.update(p.name.encode())
            h.update(p.read_bytes())
    return h.hexdigest()[:16]
