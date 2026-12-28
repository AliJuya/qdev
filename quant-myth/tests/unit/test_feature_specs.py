from qmyth.core.feature_spec import FeatureSpec
from qmyth.core.warmup import WarmupSpec


def test_feature_spec_accepts_basic_metadata() -> None:
    spec = FeatureSpec(
        name="ema_20",
        dataset="klines",
        input_columns=("close",),
        output_columns=("ema_20",),
        warmup=WarmupSpec(bars=19),
    )

    assert spec.name == "ema_20"
    assert spec.warmup.required_history == 19
