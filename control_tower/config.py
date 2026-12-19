"""Assigned configuration and deterministic input verification.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np

from delivery.grid import ROOT, City, load_instance
from delivery.identity import MEMBERS, STAMP
from oel_instance import make_instance, make_project_extension


def canonical(value: Any) -> str:
    """JSON normalization retains numeric/boolean distinctions and list order."""
    return json.dumps(value, sort_keys=True, allow_nan=False)


def validate_config(config: dict[str, Any]) -> None:
    """Validate this assigned instance, not arbitrary future generated instances."""
    ids = [cms for _, cms in MEMBERS]
    instance, _ = make_instance(ids)
    expected = {
        "schema_version": 1,
        "group_stamp": STAMP,
        "members": [{"full_name": name, "cms_id": cms} for name, cms in MEMBERS],
        "experiment_seed": sum(map(int, ids)),
        "oel_instance": instance,
        "project_extension": make_project_extension(ids),
    }
    if canonical(config) != canonical(expected):
        raise ValueError("Project configuration differs from the assigned generator, identity, or seed")


def load_project(path: Path | str | None = None) -> dict[str, Any]:
    path = Path(path) if path is not None else ROOT / "config/project_230e1f32.json"
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"Cannot read project configuration: {path}") from error
    if not isinstance(config, dict):
        raise ValueError("Project configuration must be a JSON object")
    validate_config(config)
    return config


def load_city(config: dict[str, Any] | None = None) -> City:
    config = load_project() if config is None else config
    validate_config(config)
    city, original = load_instance()
    if canonical({k: original[k] for k in config['oel_instance']}) != canonical(config['oel_instance']):
        raise ValueError("Preserved OEL metadata disagrees with project configuration")
    _, generated = make_instance([cms for _, cms in MEMBERS])
    if not np.array_equal(city.grid, generated):
        raise ValueError("Preserved city grid disagrees with the deterministic generator")
    return city


def verify_preserved_inputs() -> int:
    """Check every copied source/test/input, including local-only handouts."""
    manifest = json.loads((ROOT / "config/oel_provenance.json").read_text(encoding="utf-8"))
    for name, expected in manifest["sha256"].items():
        path = ROOT / name
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Missing or modified preserved OEL file: {name}")
    return len(manifest["sha256"])
