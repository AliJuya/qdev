import pytest

from qbridge.contracts.capabilities import BrokerCapabilities
from qbridge.core.enums import SupportLevel


def test_capability_support_level_reports_emulation() -> None:
    capabilities = BrokerCapabilities(venue="test", supports_oco=False, emulated_features=("oco",))
    assert capabilities.support_level("supports_oco") == SupportLevel.EMULATED


def test_capability_support_level_raises_on_unknown_field() -> None:
    capabilities = BrokerCapabilities(venue="test")
    with pytest.raises(AttributeError):
        capabilities.support_level("supports_magic")
