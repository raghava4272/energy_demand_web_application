from typing import Dict, List, Optional
from .solar import calculate_solar_generation, estimate_max_installable

COST_PER_KW_USD = 800.0  # approximate installed cost $/kW for ROI estimate


def estimate_cost(monthly_kwh: float, tariff_per_kwh: float) -> float:
    return monthly_kwh * tariff_per_kwh


def get_recommendations(
    peak_hour: int,
    solar_coverage_pct: float,
    monthly_kwh: float,
    sqm: float,
    yearbuilt: int,
    lat: float,
    heating_degree_hours: float,
    cooling_degree_hours: float,
) -> List[str]:
    recs = []

    if peak_hour in [13, 14, 15, 16, 17]:
        recs.append(
            f"Peak demand occurs in the afternoon ({peak_hour}:00). "
            "Shift flexible loads (EV charging, laundry, dishwashers) to before 11 AM."
        )

    if solar_coverage_pct < 30 and abs(lat) < 35:
        recs.append(
            "Your location receives strong solar irradiance. "
            "Solar installation could significantly reduce grid dependency and energy costs."
        )

    if solar_coverage_pct > 70:
        recs.append(
            "Strong solar coverage detected. Consider battery storage systems to capture "
            "excess daytime generation and reduce evening grid draw."
        )

    if sqm > 0 and monthly_kwh > 0 and (monthly_kwh / sqm) > 15:
        recs.append(
            "High energy intensity detected. An HVAC scheduling audit and LED lighting upgrade "
            "could reduce consumption by 15-25%."
        )

    if yearbuilt < 1970:
        recs.append(
            "Older building detected. Insulation upgrades and air sealing could reduce "
            "heating/cooling load by 20-30%."
        )

    if heating_degree_hours > cooling_degree_hours:
        recs.append(
            "Heating-dominated energy profile. Check boiler efficiency ratings and consider "
            "a heat pump retrofit for improved COP."
        )

    if peak_hour in [7, 8, 9]:
        recs.append(
            "Morning peak detected. Pre-cooling or pre-heating before peak tariff hours "
            "could reduce demand charges and lower costs."
        )

    if not recs:
        recs.append(
            "Energy profile looks reasonable. Continue monitoring consumption trends and "
            "consider smart metering for real-time optimization."
        )

    return recs


def _compute_solar_roi(solar_kwh_monthly: float, tariff: float, system_kw: float) -> Dict:
    annual_savings = solar_kwh_monthly * tariff * 12
    system_cost = system_kw * COST_PER_KW_USD
    payback_years = round(system_cost / annual_savings, 1) if annual_savings > 0 else None
    return {
        "annual_savings_usd": round(annual_savings, 2),
        "system_cost_estimate_usd": round(system_cost, 0),
        "payback_years": payback_years,
        "cost_per_kw": COST_PER_KW_USD,
    }


def format_report(
    building_inputs: Dict,
    hourly_kwh: List[float],
    prediction_type: str,
    tariff: float,
    currency: str,
    solar_kw: float,
    lat: float,
    weather_rows: Optional[List[Dict]] = None,
    monthly_breakdown: Optional[List[Dict]] = None,
    prediction_hour: Optional[int] = None,
    prediction_year: Optional[int] = None,
) -> Dict:
    sqm = building_inputs["sqm"]
    numberoffloors = building_inputs["numberoffloors"]
    yearbuilt = building_inputs["yearbuilt"]

    # --- Demand aggregation by mode ---
    if prediction_type == "hour":
        # Single hour — hourly_kwh is a list of 1 value
        single_kwh = hourly_kwh[0] if hourly_kwh else 0.0
        # Build 24h display: zeros except at the target hour
        display_hourly = [0.0] * 24
        if prediction_hour is not None and 0 <= prediction_hour < 24:
            display_hourly[prediction_hour] = round(single_kwh, 2)
        daily_total = round(single_kwh * 24, 1)
        monthly_total = round(single_kwh * 24 * 30, 1)
        peak_hour_idx = prediction_hour if prediction_hour is not None else 0
        peak_kwh = round(single_kwh, 2)
        daily_average = round(single_kwh, 2)

    elif prediction_type == "year":
        # hourly_kwh is all 12 months concatenated
        n_hours = len(hourly_kwh)
        n_days = n_hours // 24
        annual_total = sum(hourly_kwh)
        monthly_total = round(annual_total / 12, 1)
        daily_total = round(annual_total / max(n_days, 1), 1)

        # 24h average profile across entire year
        hourly_avg = []
        for h in range(24):
            vals = [hourly_kwh[d * 24 + h] for d in range(n_days) if d * 24 + h < n_hours]
            hourly_avg.append(sum(vals) / len(vals) if vals else 0)

        peak_hour_idx = int(max(range(24), key=lambda i: hourly_avg[i]))
        peak_kwh = round(hourly_avg[peak_hour_idx], 2)
        daily_average = round(daily_total / 24, 2)
        display_hourly = [round(v, 2) for v in hourly_avg]

    elif prediction_type == "day":
        daily_total = sum(hourly_kwh[:24])
        monthly_total = daily_total * 30
        avg_24 = hourly_kwh[:24]
        peak_hour_idx = int(max(range(24), key=lambda i: avg_24[i]))
        peak_kwh = round(avg_24[peak_hour_idx], 2)
        daily_average = round(daily_total / 24, 2)
        display_hourly = [round(v, 2) for v in avg_24]

    else:  # month
        n_hours = len(hourly_kwh)
        n_days = n_hours // 24
        monthly_total = sum(hourly_kwh)
        daily_total = monthly_total / max(n_days, 1)

        hourly_avg = []
        for h in range(24):
            vals = [hourly_kwh[d * 24 + h] for d in range(n_days) if d * 24 + h < n_hours]
            hourly_avg.append(sum(vals) / len(vals) if vals else 0)

        peak_hour_idx = int(max(range(24), key=lambda i: hourly_avg[i]))
        peak_kwh = round(hourly_avg[peak_hour_idx], 2)
        daily_average = round(daily_total / 24, 2)
        display_hourly = [round(v, 2) for v in hourly_avg]

    monthly_total = round(monthly_total, 1)
    daily_total = round(daily_total, 1)
    monthly_cost = round(estimate_cost(monthly_total, tariff), 2)

    # --- Solar calculation ---
    solar_gen: Dict = {
        "system_kw": solar_kw, "auto_sized": False,
        "max_installable_kw": 0, "total_kwh": 0,
        "hourly_profile": [0.0] * 24, "coverage_pct": 0,
        "solar_monthly_kwh": 0, "grid_kwh": monthly_total,
        "specific_yield_kwh_per_kwp": 0, "capacity_details": {},
        "roi": None,
    }

    # Always compute max installable for potential display
    cap = estimate_max_installable(sqm, numberoffloors, lat)

    if solar_kw > 0 and weather_rows:
        raw = calculate_solar_generation(
            weather_rows=weather_rows,
            system_kw=solar_kw,
            lat=lat,
            sqm=sqm,
            numberoffloors=numberoffloors,
        )
        # Scale total_kwh to monthly equivalent
        n_days_weather = len(weather_rows) // 24
        if n_days_weather > 0:
            daily_solar_avg = raw["total_kwh"] / n_days_weather
            solar_monthly_kwh = daily_solar_avg * 30
        else:
            solar_monthly_kwh = raw["total_kwh"]

        coverage_pct = min(solar_monthly_kwh / monthly_total, 1.0) * 100 if monthly_total > 0 else 0
        grid_kwh = max(monthly_total - solar_monthly_kwh, 0)

        roi = _compute_solar_roi(solar_monthly_kwh, tariff, solar_kw)

        solar_gen = {
            "system_kw": raw["system_kw"],
            "auto_sized": raw["auto_sized"],
            "max_installable_kw": cap["max_installable_kw"],
            "optimal_tilt_deg": raw["optimal_tilt_deg"],
            "total_kwh": raw["total_kwh"],
            "hourly_profile": raw["hourly_profile"],
            "solar_monthly_kwh": round(solar_monthly_kwh, 1),
            "coverage_pct": round(coverage_pct, 1),
            "grid_kwh": round(grid_kwh, 1),
            "specific_yield_kwh_per_kwp": raw["specific_yield_kwh_per_kwp"],
            "capacity_details": raw["capacity_details"],
            "roi": roi,
        }
    else:
        solar_gen["max_installable_kw"] = cap["max_installable_kw"]

    grid_kwh = solar_gen["grid_kwh"]
    grid_cost = round(grid_kwh * tariff, 2)
    solar_savings = round(monthly_cost - grid_cost, 2)

    # --- Degree hours ---
    heating_dh = 0.0
    cooling_dh = 0.0
    if weather_rows:
        for row in weather_rows:
            t = row.get("airTemperature", 15)
            heating_dh += max(18 - t, 0)
            cooling_dh += max(t - 18, 0)

    recs = get_recommendations(
        peak_hour=peak_hour_idx,
        solar_coverage_pct=solar_gen["coverage_pct"],
        monthly_kwh=monthly_total,
        sqm=sqm,
        yearbuilt=yearbuilt,
        lat=lat,
        heating_degree_hours=heating_dh,
        cooling_degree_hours=cooling_dh,
    )

    # --- Energy intensity ---
    intensity_kwh_sqm_day = (monthly_total / sqm / 30) if sqm > 0 else 0
    if intensity_kwh_sqm_day < 5:
        intensity_label, intensity_color = "Efficient", "green"
    elif intensity_kwh_sqm_day < 15:
        intensity_label, intensity_color = "Average", "amber"
    else:
        intensity_label, intensity_color = "High intensity", "red"

    return {
        "building": {
            "type": building_inputs["primaryspaceusage"],
            "sub_type": building_inputs["sub_primaryspaceusage"],
            "sqm": sqm,
            "floors": numberoffloors,
            "year_built": yearbuilt,
            "lat": lat,
            "lng": building_inputs["lng"],
        },
        "period": {
            "type": prediction_type,
            "date": building_inputs.get("date"),
            "hour": prediction_hour,
            "month_year": building_inputs.get("month_year"),
            "year": prediction_year,
        },
        "demand": {
            "hourly_kwh": display_hourly,
            "daily_total": daily_total,
            "monthly_total": monthly_total,
            "peak_hour": peak_hour_idx,
            "peak_kwh": peak_kwh,
            "daily_average": daily_average,
            "monthly_breakdown": monthly_breakdown,
            "intensity_kwh_sqm_day": round(intensity_kwh_sqm_day, 2),
            "intensity_label": intensity_label,
            "intensity_color": intensity_color,
        },
        "cost": {
            "monthly_cost": monthly_cost,
            "grid_cost": grid_cost,
            "solar_savings": solar_savings,
            "currency": currency,
            "tariff": tariff,
        },
        "solar": solar_gen,
        "recommendations": recs,
        "model_info": {
            "model": "Retired planning estimate",
            "version": "1.0",
            "framework": "XGBoost",
        },
    }
