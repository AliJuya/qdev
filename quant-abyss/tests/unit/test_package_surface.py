from qabyss import Abyss, AbyssAPI, CoverageAPI, DataRequest


def test_public_package_surface_exports_expected_names() -> None:
    assert Abyss is AbyssAPI
    assert CoverageAPI.__name__ == "CoverageAPI"
    assert DataRequest.__name__ == "DataRequest"
