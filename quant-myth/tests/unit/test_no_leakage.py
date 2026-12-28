import pytest

from qmyth.core.errors import LeakageError
from qmyth.core.feature_spec import FeatureSpec
from qmyth.core.leakage import LeakageSpec


def test_feature_spec_blocks_lookahead_for_causal_features() -> None:
    with pytest.raises(LeakageError):
        FeatureSpec(name="bad_feature", dataset="klines", leakage=LeakageSpec(lookahead_bars=1))
