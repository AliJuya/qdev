from __future__ import annotations

from pathlib import Path

import yaml

from qbridge.config.defaults import DEFAULT_PROFILE_DIR
from qbridge.config.profiles import BrokerProfile


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = PACKAGE_ROOT.parent.parent if PACKAGE_ROOT.parent.name == "src" else PACKAGE_ROOT.parent


def _resolve_root(root: str | Path) -> Path:
    root_path = Path(root)
    candidate_dir = root_path / DEFAULT_PROFILE_DIR
    if candidate_dir.exists():
        return root_path
    if str(root_path) in {"", "."}:
        return REPO_ROOT
    return root_path


def load_profile(profile_name: str, *, root: str | Path = ".") -> BrokerProfile:
    path = _resolve_root(root) / DEFAULT_PROFILE_DIR / f"{profile_name}.yaml"
    with path.open("r", encoding="utf-8") as handle:
        payload = yaml.safe_load(handle) or {}
    if "profile_name" not in payload:
        payload["profile_name"] = profile_name
    return BrokerProfile.model_validate(payload)
