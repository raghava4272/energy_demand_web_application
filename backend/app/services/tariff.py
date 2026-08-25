import requests

DEFAULT_TARIFF = 0.12
TARIFF_AS_OF_YEAR = 2024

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

TIMEZONE_ZONE_MAP = {
    "Europe/London": "GB", "Europe/Berlin": "DE", "Europe/Paris": "FR",
    "Europe/Rome": "IT", "Europe/Madrid": "ES", "Europe/Amsterdam": "NL",
    "Europe/Brussels": "BE", "Europe/Copenhagen": "DK", "Europe/Stockholm": "SE",
    "Europe/Oslo": "NO", "Europe/Helsinki": "FI", "Europe/Warsaw": "PL",
    "Europe/Vienna": "AT", "Europe/Zurich": "CH", "Europe/Lisbon": "PT",
    "Europe/Dublin": "IE", "Europe/Prague": "CZ", "Europe/Budapest": "HU",
    "Europe/Bucharest": "RO", "Europe/Athens": "GR",
    "Asia/Kolkata": "IN", "Asia/Calcutta": "IN", "Asia/Tokyo": "JP",
    "Asia/Seoul": "KR", "Asia/Singapore": "SG", "Asia/Shanghai": "CN",
    "Asia/Hong_Kong": "HK", "Asia/Taipei": "TW",
    "Australia/Sydney": "AU", "Australia/Melbourne": "AU",
    "Pacific/Auckland": "NZ", "Africa/Johannesburg": "ZA",
    "Africa/Cairo": "EG", "Asia/Jerusalem": "IL", "Asia/Riyadh": "SA",
    "Asia/Dubai": "AE", "Europe/Istanbul": "TR",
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
    """Return an explicitly labelled regional estimate, never a fake live rate."""

    timezone_name = None
    try:
        response = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat,
                "longitude": lng,
                "current": "temperature_2m",
                "timezone": "auto",
            },
            timeout=5,
        )
        response.raise_for_status()
        timezone_name = response.json().get("timezone")
    except Exception:
        timezone_name = None

    zone = TIMEZONE_ZONE_MAP.get(timezone_name)
    if zone:
        return {
            "tariff_per_kwh": _lookup_price_for_zone(zone),
            "currency": "USD",
            "zone": zone,
            "country": _zone_to_country(zone),
            "source": "regional_estimate",
            "zone_source": "open_meteo_timezone",
            "as_of_year": TARIFF_AS_OF_YEAR,
            "is_live": False,
        }
    return {
        "tariff_per_kwh": DEFAULT_TARIFF,
        "currency": "USD",
        "zone": None,
        "country": "Unknown",
        "source": "default_estimate",
        "zone_source": None,
        "as_of_year": TARIFF_AS_OF_YEAR,
        "is_live": False,
    }
