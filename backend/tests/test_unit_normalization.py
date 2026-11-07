from app.services.ingestion import normalize_unit


def test_normalize_microgram_unit():
    unit, multiplier = normalize_unit("µg/m³")

    assert unit == "µg/m³"
    assert multiplier == 1.0


def test_normalize_microgram_without_superscript():
    unit, multiplier = normalize_unit("ug/m3")

    assert unit == "µg/m³"
    assert multiplier == 1.0


def test_normalize_milligram_unit():
    unit, multiplier = normalize_unit("mg/m³")

    assert unit == "µg/m³"
    assert multiplier == 1000.0


def test_reject_unsupported_unit():
    unit, multiplier = normalize_unit("ppm")

    assert unit is None
    assert multiplier is None