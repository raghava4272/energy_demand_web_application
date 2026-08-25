"""Prediction-scale transformations shared by model pipelines."""

from math import expm1


def log_density_to_kwh(predicted_log_density: float, sqm: float) -> float:
    """Convert a log1p(kWh/m²) prediction to non-negative building kWh."""
    return max(expm1(float(predicted_log_density)) * float(sqm), 0.0)


def safe_divide(numerator: float, denominator: float, fallback: float = 0.0) -> float:
    """Divide while guarding against zero or missing denominators."""
    return numerator / denominator if denominator else fallback
