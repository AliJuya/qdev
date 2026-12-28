from qmyth import AbyssFrameSource, FeatureFrame, QuantMythAPI


def test_public_package_surface_exports_expected_names() -> None:
    assert QuantMythAPI.__name__ == "QuantMythAPI"
    assert AbyssFrameSource.__name__ == "AbyssFrameSource"
    assert FeatureFrame.__name__ == "FeatureFrame"
