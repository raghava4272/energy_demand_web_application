"""
Physics-based PV solar generation calculator.

References:
- Liu-Jordan isotropic model (Liu & Jordan, 1960)
- Solar declination: Spencer (1971), Solar Energy 13(2):232
- NOCT thermal model: King et al., Sandia SAND2004-3535
- PV output with temperature: Skoplaki & Palyvos, Solar Energy 83 (2009) 614-624
- NFPA 1 Fire Code §11.12 — 0.75 usable roof fraction after setbacks
"""

from math import sin, cos, tan, pi, radians, degrees, acos, exp, sqrt
from typing import Dict, List, Optional


# PV system constants
PANEL_AREA_M2 = 1.722       # Standard 400 Wp panel footprint (m²)
PANEL_WP = 400               # Watts peak per panel
NOCT = 45.0                  # Nominal Operating Cell Temperature (°C) — Sandia
GAMMA = -0.0035              # Temperature coefficient per °C (Skoplaki & Palyvos)
PR = 0.80                    # Performance ratio — IEA PVPS standard
GROUND_REFLECTANCE = 0.2     # ρ — urban ground albedo

# Shared planning-contract constants. These match the unchanged UI's stated
# rooftop assumptions and are used by standalone, next-hour, and monthly paths.
PLANNING_SUITABILITY = 0.75
PLANNING_GCR = 0.65
PLANNING_PANEL_AREA_M2 = 1.7
PLANNING_ETA_REF = 0.20
PLANNING_GAMMA = -0.0045
PLANNING_PR = 0.75
PLANNING_ALBEDO = 0.20
PLANNING_COS_ZENITH = 0.866


def calculate_planning_solar(
    *,
    sqm: float,
    numberoffloors: float,
    ghi_kwh_per_m2: float,
    air_temperature: float,
    wind_speed_mps: float,
    dni_kwh_per_m2: float | None = None,
    dhi_kwh_per_m2: float | None = None,
    custom_solar_area_m2: float | None = None,
    period_multiplier: float = 1.0,
    irradiance_hours: float = 1.0,
) -> dict:
    """Calculate PV output from one representative irradiance period.

    Irradiance inputs are energy totals in kWh/m² for the representative
    period. ``period_multiplier`` expands that period (for example, an average
    day multiplied by 30). This prevents daily radiation from being mistaken
    for one target hour.
    """

    roof_area = float(sqm) / max(float(numberoffloors), 1.0)
    if custom_solar_area_m2 is not None and custom_solar_area_m2 > 0:
        suitable_roof = float(custom_solar_area_m2)
        area_source = "custom (user-defined)"
    else:
        suitable_roof = roof_area * PLANNING_SUITABILITY
        area_source = "auto (rooftop formula)"
    panel_usable_area = suitable_roof * PLANNING_GCR
    panel_count = max(int(panel_usable_area / PLANNING_PANEL_AREA_M2), 0)

    ghi = max(float(ghi_kwh_per_m2), 0.0)
    estimated_components = dni_kwh_per_m2 is None or dhi_kwh_per_m2 is None
    if estimated_components:
        dni, dhi = ghi * 0.55, ghi * 0.25
    else:
        dni = max(float(dni_kwh_per_m2), 0.0)
        dhi = max(float(dhi_kwh_per_m2), 0.0)
    poa = max(
        dhi + dni * PLANNING_COS_ZENITH + ghi * PLANNING_ALBEDO * 0.5,
        0.0,
    )

    hours = max(float(irradiance_hours), 1.0)
    poa_wm2 = poa * 1000.0 / hours
    wind = max(float(wind_speed_mps), 0.1)
    heat_loss = 5.7 + 3.8 * wind
    cell_temperature = float(air_temperature) + (
        (NOCT - 20.0) / 800.0
    ) * poa_wm2 * 9.5 / heat_loss
    effective_efficiency = max(
        PLANNING_ETA_REF
        * (1 + PLANNING_GAMMA * (cell_temperature - 25.0)),
        0.01,
    )
    energy_per_panel = (
        poa * PLANNING_PANEL_AREA_M2 * effective_efficiency * PLANNING_PR
    )
    period_solar_kwh = panel_count * energy_per_panel * max(period_multiplier, 0.0)

    return {
        "roof_area_m2": round(roof_area, 1),
        # These public fields describe the area that can actually be occupied
        # by panels after suitability and ground-coverage constraints.
        "usable_roof_m2": round(panel_usable_area, 1),
        "solar_area_used_m2": round(panel_usable_area, 1),
        "n_panels": panel_count,
        "system_capacity_kwp": round(
            panel_count * PLANNING_PANEL_AREA_M2 * PLANNING_ETA_REF,
            2,
        ),
        "poa_kwh_per_m2": round(poa, 3),
        "cell_temperature_c": round(cell_temperature, 1),
        "effective_efficiency_pct": round(effective_efficiency * 100, 2),
        "period_solar_kwh": round(period_solar_kwh, 2),
        "area_source": area_source,
        "dni_dhi_estimated": estimated_components,
        "calculation_version": "planning-pv-v2",
    }


def _day_of_year(month: int, day: int = 15) -> int:
    """Return approximate day-of-year for the given month/day."""
    days = [0, 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    return sum(days[:month]) + day


def _solar_declination(day_of_year: int) -> float:
    """
    Solar declination in degrees using Spencer (1971) formula.
    B = 2π(doy-1)/365
    dec = (0.006918 - 0.399912·cos(B) + 0.070257·sin(B)) [rad] → degrees
    """
    B = 2 * pi * (day_of_year - 1) / 365
    dec_rad = 0.006918 - 0.399912 * cos(B) + 0.070257 * sin(B)
    return degrees(dec_rad)


def _compute_gti(
    ghi: float, dni: float, dhi: float,
    lat_deg: float, hour: int, day_of_year: int, tilt_deg: float
) -> float:
    """
    Irradiance on tilted surface (GTI) — Liu-Jordan isotropic sky model.

    GTI = DNI·cos(θ) + DHI·(1+cos(tilt))/2 + GHI·ρ·(1-cos(tilt))/2

    θ  = angle of incidence on panel (south-facing, tilt = optimal)
    ρ  = ground reflectance (GROUND_REFLECTANCE)
    """
    if ghi <= 0 and dni <= 0 and dhi <= 0:
        return 0.0

    lat_rad = radians(lat_deg)
    tilt_rad = radians(tilt_deg)
    dec_deg = _solar_declination(day_of_year)
    dec_rad = radians(dec_deg)

    # Hour angle: 15° per hour from solar noon
    hour_angle_rad = radians((hour - 12) * 15)

    # cos(zenith angle)
    cos_zenith = (sin(lat_rad) * sin(dec_rad) +
                  cos(lat_rad) * cos(dec_rad) * cos(hour_angle_rad))
    cos_zenith = max(cos_zenith, 0.0)

    # cos(angle of incidence) on south-facing tilted surface
    # For southern hemisphere panels face north → tilt sign changes, simplified here
    # with abs(lat) so south-facing always points equator-ward
    effective_lat = lat_deg if lat_deg >= 0 else -lat_deg
    tilt_used = min(effective_lat, 35.0)
    lat_minus_tilt_rad = radians(effective_lat - tilt_used)

    cos_theta = (sin(dec_rad) * sin(lat_minus_tilt_rad) +
                 cos(dec_rad) * cos(hour_angle_rad) * cos(lat_minus_tilt_rad))
    cos_theta = max(cos_theta, 0.0)

    # Liu-Jordan components
    direct = dni * cos_theta
    diffuse = dhi * (1 + cos(tilt_rad)) / 2
    reflected = ghi * GROUND_REFLECTANCE * (1 - cos(tilt_rad)) / 2

    return max(direct + diffuse + reflected, 0.0)


def _cell_temperature(t_ambient: float, ghi: float) -> float:
    """NOCT thermal model — King et al. Sandia SAND2004-3535."""
    return t_ambient + ghi * (NOCT - 20.0) / 800.0


def _pv_output_kwh(gti: float, t_cell: float, system_kw: float) -> float:
    """
    Hourly PV energy output in kWh — Skoplaki & Palyvos (2009).

    P_out = P_rated × (GTI/1000) × (1 + γ·(T_cell - 25)) × PR
    Energy = P_out [kW] × 1 h = kWh
    """
    if gti <= 0 or system_kw <= 0:
        return 0.0
    p_rated_kw = system_kw
    p_out_kw = p_rated_kw * (gti / 1000.0) * (1 + GAMMA * (t_cell - 25.0)) * PR
    return max(p_out_kw, 0.0)


def estimate_max_installable(sqm: float, numberoffloors: int, lat: float) -> Dict:
    """
    Estimate maximum rooftop PV capacity from building footprint.

    roof_footprint = sqm / floors
    usable = footprint × 0.75   (NFPA 1 §11.12 fire setbacks)
    packing_factor = max(0.90 - (|lat|/45)×0.25, 0.55)   (row-shading)
    n_panels = int(usable × packing_factor / 1.722)
    max_kw = n_panels × 0.4
    """
    tilt_deg = min(abs(lat), 35.0)
    roof_footprint = sqm / max(numberoffloors, 1)
    usable = roof_footprint * 0.75
    packing_factor = max(0.90 - (abs(lat) / 45.0) * 0.25, 0.55)
    net_panel_area = usable * packing_factor
    n_panels = int(net_panel_area / PANEL_AREA_M2)
    max_kw = n_panels * (PANEL_WP / 1000.0)

    return {
        "max_installable_kw": round(max_kw, 1),
        "n_panels": n_panels,
        "roof_footprint_sqm": round(roof_footprint, 1),
        "usable_roof_sqm": round(usable, 1),
        "packing_factor": round(packing_factor, 3),
        "assumed_tilt_deg": tilt_deg,
    }


def calculate_solar_generation(
    weather_rows: List[Dict],
    system_kw: float,
    lat: float,
    sqm: float,
    numberoffloors: int,
) -> Dict:
    """
    Compute hourly PV generation for the supplied weather rows.

    Returns full generation profile including:
      - total_kwh, hourly_kwh list, avg_daily_kwh
      - 24-value avg hourly_profile
      - capacity_details (roof sizing)
      - specific_yield (kWh/kWp)
    """
    tilt_deg = min(abs(lat), 35.0)
    capacity_details = estimate_max_installable(sqm, numberoffloors, lat)

    auto_sized = system_kw <= 0
    if auto_sized:
        system_kw = capacity_details["max_installable_kw"]
    if system_kw <= 0:
        system_kw = 1.0  # safety floor

    hourly_kwh: List[float] = []

    for row in weather_rows:
        hour = row.get("hour", 12)
        month = row.get("month", 6)
        doy = _day_of_year(month, 15)

        ghi = float(row.get("ghi_wm2") or 0)
        dni = float(row.get("dni_wm2") or 0)
        dhi = float(row.get("dhi_wm2") or 0)
        t_air = float(row.get("airTemperature") or 20)

        gti = _compute_gti(ghi, dni, dhi, lat, hour, doy, tilt_deg)
        t_cell = _cell_temperature(t_air, ghi)
        kwh = _pv_output_kwh(gti, t_cell, system_kw)
        hourly_kwh.append(round(kwh, 4))

    total_kwh = sum(hourly_kwh)
    n_hours = len(hourly_kwh)
    n_days = max(n_hours // 24, 1)

    daily_totals = []
    for d in range(n_days):
        chunk = hourly_kwh[d * 24: (d + 1) * 24]
        daily_totals.append(round(sum(chunk), 2))

    hourly_profile = []
    for h in range(24):
        vals = [hourly_kwh[d * 24 + h] for d in range(n_days) if d * 24 + h < n_hours]
        hourly_profile.append(round(sum(vals) / len(vals), 3) if vals else 0.0)

    peak_hour = int(max(range(24), key=lambda i: hourly_profile[i]))
    specific_yield = total_kwh / system_kw if system_kw > 0 else 0.0

    return {
        "system_kw": round(system_kw, 1),
        "auto_sized": auto_sized,
        "max_installable_kw": capacity_details["max_installable_kw"],
        "optimal_tilt_deg": tilt_deg,
        "total_kwh": round(total_kwh, 1),
        "daily_totals_kwh": daily_totals,
        "avg_daily_kwh": round(total_kwh / n_days, 2),
        "hourly_kwh": hourly_kwh,
        "hourly_profile": hourly_profile,
        "peak_hour": peak_hour,
        "specific_yield_kwh_per_kwp": round(specific_yield, 1),
        "capacity_details": {
            "roof_footprint_sqm": capacity_details["roof_footprint_sqm"],
            "usable_roof_sqm": capacity_details["usable_roof_sqm"],
            "n_panels": capacity_details["n_panels"],
            "packing_factor": capacity_details["packing_factor"],
            "assumed_tilt_deg": tilt_deg,
        },
    }
