import os
import requests

ELECTRICITY_MAPS_BASE = "https://api.electricitymap.org/v3"
DEFAULT_TARIFF = 0.12

# Zone-prefix → average retail electricity price (USD/kWh)
# Sources: IEA Energy Prices 2024, EIA, Eurostat, national statistics
# Matched by startswith() — longest prefix wins (e.g. "US-CAL-CISO" → "US-CAL" before "US")
ZONE_PRICE_TABLE: dict = {
    # United States — regional (EIA 2024)
    "US-CAL": 0.26,
    "US-NW":  0.10,
    "US-TEX": 0.13,
    "US-NE":  0.22,
    "US-NY":  0.21,
    "US-SE":  0.12,
    "US-SW":  0.12,
    "US-MIDW": 0.11,
    "US":     0.13,
    # Europe (Eurostat 2024, household rates)
    "DE":     0.38,
    "DK":     0.36,
    "IT":     0.28,
    "ES":     0.22,
    "FR":     0.21,
    "GB":     0.29,
    "NL":     0.31,
    "BE":     0.30,
    "SE":     0.14,
    "NO":     0.09,
    "FI":     0.15,
    "PL":     0.18,
    "AT":     0.24,
    "CH":     0.23,
    "PT":     0.22,
    "IE":     0.32,
    "CZ":     0.22,
    "HU":     0.14,
    "RO":     0.17,
    "GR":     0.19,
    # Asia-Pacific
    "AU":     0.22,
    "JP":     0.24,
    "KR":     0.11,
    "SG":     0.19,
    "IN":     0.08,
    "CN":     0.08,
    "TW":     0.09,
    "HK":     0.14,
    "NZ":     0.20,
    # Americas
    "CA":     0.13,
    "MX":     0.09,
    "BR":     0.10,
    "AR":     0.04,
    "CL":     0.16,
    "CO":     0.07,
    # Middle East / Africa
    "ZA":     0.12,
    "EG":     0.03,
    "IL":     0.16,
    "SA":     0.05,
    "AE":     0.08,
    "TR":     0.11,
    "__default__": DEFAULT_TARIFF,
}

ZONE_COUNTRY_MAP: dict = {
    "US": "United States", "DE": "Germany", "DK": "Denmark",
    "IT": "Italy", "ES": "Spain", "FR": "France", "GB": "United Kingdom",
    "NL": "Netherlands", "BE": "Belgium", "SE": "Sweden", "NO": "Norway",
    "FI": "Finland", "PL": "Poland", "AT": "Austria", "CH": "Switzerland",
    "PT": "Portugal", "IE": "Ireland", "CZ": "Czech Republic", "HU": "Hungary",
    "RO": "Romania", "GR": "Greece", "AU": "Australia", "JP": "Japan",
    "KR": "South Korea", "SG": "Singapore", "IN": "India", "CN": "China",
    "TW": "Taiwan", "HK": "Hong Kong", "NZ": "New Zealand", "CA": "Canada",
    "MX": "Mexico", "BR": "Brazil", "AR": "Argentina", "CL": "Chile",
    "CO": "Colombia", "ZA": "South Africa", "EG": "Egypt", "IL": "Israel",
    "SA": "Saudi Arabia", "AE": "United Arab Emirates", "TR": "Turkey",
}


def _lookup_price_for_zone(zone: str) -> float:
    for key in sorted(ZONE_PRICE_TABLE.keys(), key=len, reverse=True):
        if key == "__default__":
            continue
        if zone.upper().startswith(key.upper()):
            return ZONE_PRICE_TABLE[key]
    return ZONE_PRICE_TABLE["__default__"]


def _zone_to_country(zone: str) -> str:
    prefix = zone.split("-")[0].upper()
    return ZONE_COUNTRY_MAP.get(prefix, "Unknown")


def get_energy_price(lat: float, lng: float) -> dict:
    """
    Returns estimated retail electricity tariff for the given coordinates.
    Uses Electricity Maps API to determine the grid zone, then maps zone → price.
    Never raises — falls back to DEFAULT_TARIFF on any error or missing API key.
    """
    api_key = os.getenv("ELECTRICITY_MAPS_API_KEY", "")
    if not api_key or api_key == "your_key_here":
        return {
            "tariff_per_kwh": DEFAULT_TARIFF,
            "currency": "USD",
            "zone": None,
            "country": "Unknown",
            "source": "default",
        }

    try:
        resp = requests.get(
            f"{ELECTRICITY_MAPS_BASE}/carbon-intensity/latest",
            params={"lat": lat, "lon": lng},
            headers={"auth-token": api_key},
            timeout=6,
        )
        if not resp.ok:
            raise ValueError(f"API returned {resp.status_code}")

        data = resp.json()
        zone = data.get("zone")
        if not zone:
            raise ValueError("No zone in API response")

        tariff = _lookup_price_for_zone(zone)
        country = _zone_to_country(zone)

        return {
            "tariff_per_kwh": tariff,
            "currency": "USD",
            "zone": zone,
            "country": country,
            "source": "electricity_maps",
        }

    except Exception:
        return {
            "tariff_per_kwh": DEFAULT_TARIFF,
            "currency": "USD",
            "zone": None,
            "country": "Unknown",
            "source": "static_fallback",
        }
