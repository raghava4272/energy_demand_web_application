from app.ml.btx.xgboost_predictor import encode_feature_row, engineer_features


def _row(**overrides):
    values = {
        "timestamp": "2026-08-25T12:00:00+00:00",
        "site_timezone": "America/Los_Angeles",
        "sqm": 4500,
        "numberoffloors": 6,
        "yearbuilt": 1990,
        "primaryspaceusage": "Office",
        "sub_primaryspaceusage": "Administrative",
        "airTemperature": 20,
        "dewTemperature": 10,
        "cloudCoverage": 3,
        "precipDepth1HR": 0,
        "seaLvlPressure": 1013,
        "windDirection": 180,
        "windSpeed": 3,
        "cons_lag1": 135,
        "cons_lag24": 138,
        "cons_lag168": 132,
    }
    values.update(overrides)
    return values


def test_calendar_features_use_the_building_local_timezone():
    features = engineer_features(_row())

    # 12:00 UTC is 05:00 in California during daylight-saving time.
    assert features["hour"] == 5
    assert features["is_business_hour"] == 0


def test_ui_category_aliases_resolve_to_fitted_encoder_vocabulary():
    features = engineer_features(_row())
    encoded = encode_feature_row(features)

    assert features["sub_primaryspaceusage"] == "Office"
    assert -1 not in encoded


def test_bdg2_public_service_labels_are_supported_without_unknown_encoding():
    features = engineer_features(
        _row(
            primaryspaceusage="Public services",
            sub_primaryspaceusage="Library",
        )
    )
    encoded = encode_feature_row(features)

    assert features["primaryspaceusage"] == "Public services"
    assert features["sub_primaryspaceusage"] == "Library"
    assert -1 not in encoded
