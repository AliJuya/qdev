from __future__ import annotations

from qvisus.contracts.overlays import Marker, OverlaySpec
from qvisus.contracts.signals import SignalRecord


def signal_overlay(signals: tuple[SignalRecord, ...]) -> OverlaySpec:
    markers = tuple(
        Marker(
            ts=signal.ts,
            label=signal.side,
            kind="signal",
            color="#4fd1c5",
            metadata={"signal_id": signal.signal_id, "score": signal.score},
        )
        for signal in signals
    )
    return OverlaySpec(overlay_id="signals", kind="signal_markers", markers=markers)

