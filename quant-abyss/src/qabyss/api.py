from qabyss._version import __version__
from qabyss.core.request import DataRequest
from qabyss.provider.abyss_api import AbyssAPI
from qabyss.provider.coverage import CoverageAPI

PACKAGE_NAME = "quant-abyss"
API_VERSION = "v1"
Abyss = AbyssAPI

__all__ = [
    "__version__",
    "PACKAGE_NAME",
    "API_VERSION",
    "Abyss",
    "AbyssAPI",
    "CoverageAPI",
    "DataRequest",
]
