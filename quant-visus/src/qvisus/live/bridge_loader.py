from __future__ import annotations

from pathlib import Path
import sys
from typing import Any

from qvisus.core.errors import LiveRuntimeNotReadyError


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = PACKAGE_ROOT.parent.parent if PACKAGE_ROOT.parent.name == "src" else PACKAGE_ROOT.parent


def _candidate_quantbridge_repo_roots() -> tuple[Path, ...]:
    workspace_root = REPO_ROOT.parent
    cwd_parent = Path.cwd().resolve().parent
    candidates = (
        workspace_root / "quant-bridge",
        workspace_root / "QuantBridge",
        cwd_parent / "quant-bridge",
        cwd_parent / "QuantBridge",
    )
    unique: list[Path] = []
    seen: set[Path] = set()
    for candidate in candidates:
        resolved = candidate.resolve()
        if resolved not in seen:
            seen.add(resolved)
            unique.append(candidate)
    return tuple(unique)


def resolve_quantbridge_repo_root() -> Path:
    for candidate in _candidate_quantbridge_repo_roots():
        if candidate.exists():
            return candidate
    raise LiveRuntimeNotReadyError("No sibling quant-bridge or QuantBridge repository was found next to QuantVisus.")


def resolve_quantbridge_class():
    try:
        from qbridge.api import QuantBridge
    except ImportError:
        candidate = resolve_quantbridge_repo_root()
        for path in (candidate / "src", candidate):
            path_text = str(path)
            if path_text not in sys.path:
                sys.path.insert(0, path_text)
        from qbridge.api import QuantBridge
    return QuantBridge


def build_bridge_from_profile(profile: str) -> Any:
    quant_bridge = resolve_quantbridge_class()
    try:
        repo_root = resolve_quantbridge_repo_root()
        return quant_bridge.from_profile(profile, root=repo_root)
    except Exception as exc:
        raise LiveRuntimeNotReadyError(
            f"Failed to build QuantBridge profile {profile!r}. Ensure quant-bridge is installed and the profile is valid."
        ) from exc
