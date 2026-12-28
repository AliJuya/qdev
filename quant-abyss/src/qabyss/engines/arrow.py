from __future__ import annotations

from pathlib import Path

from qabyss.core.request import DataRequest
from qabyss.core.result import DataScanResult
from qabyss.datasets.registry import resolve_dataset


def scan_request(
    *,
    root: Path | None,
    exchange: str,
    market: str,
    request: DataRequest,
) -> DataScanResult:
    if request.engine != "arrow":
        raise ValueError(f"unsupported engine for this milestone: {request.engine}")
    spec = resolve_dataset(request.dataset)
    spec.validate_request(request)
    if spec.arrow_scanner is None:
        raise NotImplementedError(f"dataset '{spec.name}' does not have an Arrow scan implementation yet")
    return spec.arrow_scanner(root, exchange, market, request, spec)


def read_request(
    *,
    root: Path | None,
    exchange: str,
    market: str,
    request: DataRequest,
):
    return scan_request(root=root, exchange=exchange, market=market, request=request).collect(request.output)
