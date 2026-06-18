// Solar energy calculation utility
// Reuses physics from backend but runs on frontend for real-time calculation

const SOLAR_CONSTANTS = {
  SUITABILITY: 0.75,        // roof suitability factor
  GCR: 0.65,                // ground coverage ratio
  PANEL_AREA: 1.7,          // m² per panel
  NOCT: 45,                 // Nominal Operating Cell Temperature (°C)
  ETA_REF: 0.20,            // reference efficiency (20%)
  GAMMA: -0.0045,           // temperature coefficient (/°C)
  PR: 0.75,                 // performance ratio
  ALBEDO: 0.20,             // ground albedo
  COS_ZENITH: 0.866,        // typical sun angle
  DAYTIME_HOURS: 13,        // avg daylight hours per day
}

/**
 * Calculate solar generation for a single hour
 * @param {number} ghi - Global Horizontal Irradiance (kWh/m²)
 * @param {number} dni - Normal Irradiance (kWh/m²) - estimated if not provided
 * @param {number} dhi - Diffuse Horizontal Irradiance (kWh/m²) - estimated if not provided
 * @param {number} temp - Air temperature (°C)
 * @param {number} wind - Wind speed (km/h)
 * @param {number} sqm - Building floor area (m²)
 * @param {number} floors - Number of floors
 * @returns {object} { solar_kwh, efficiency_pct, cell_temperature_c }
 */
export function calculateSolarHour(ghi, dni = null, dhi = null, temp, wind, sqm, floors) {
  if (!ghi || ghi <= 0) return { solar_kwh: 0, efficiency_pct: 0, cell_temperature_c: temp }

  // Estimate DNI/DHI if not provided
  const dniVal = dni || ghi * 0.55
  const dhiVal = dhi || ghi * 0.25

  // POA: Plane-of-Array irradiance (Hay & Davies 1980)
  const poa = dhiVal + dniVal * SOLAR_CONSTANTS.COS_ZENITH + ghi * SOLAR_CONSTANTS.ALBEDO * 0.5

  // Convert to W/m² for NOCT calculation
  const poa_wm2 = (poa * 1000) / SOLAR_CONSTANTS.DAYTIME_HOURS

  // Cell temperature (NOCT model, IEC 61215)
  const windFactored = Math.max(wind, 0.1)
  const cell_temperature = temp + ((SOLAR_CONSTANTS.NOCT - 20) / 800) * poa_wm2 / (5.7 + 3.8 * windFactored / 9.5)

  // Effective efficiency (Skoplaki & Palyvos 2009)
  const eta_eff = Math.max(SOLAR_CONSTANTS.ETA_REF * (1 + SOLAR_CONSTANTS.GAMMA * (cell_temperature - 25)), 0.01)

  // Panel count
  const roof_area = sqm / Math.max(floors, 1)
  const usable_roof = roof_area * SOLAR_CONSTANTS.SUITABILITY
  const n_panels = Math.max(Math.floor((usable_roof * SOLAR_CONSTANTS.GCR) / SOLAR_CONSTANTS.PANEL_AREA), 0)

  // Energy per hour (Lorenzo 2011)
  const e_panel = poa * SOLAR_CONSTANTS.PANEL_AREA * eta_eff * SOLAR_CONSTANTS.PR
  const solar_kwh = Math.max(n_panels * e_panel, 0)

  return {
    solar_kwh: parseFloat(solar_kwh.toFixed(2)),
    efficiency_pct: parseFloat((eta_eff * 100).toFixed(1)),
    cell_temperature_c: parseFloat(cell_temperature.toFixed(1)),
    n_panels,
    roof_area_m2: parseFloat(roof_area.toFixed(1)),
  }
}

/**
 * Calculate solar generation for a day (daily GHI)
 * @param {number} ghi_daily - Daily GHI (kWh/m²/day)
 * @param {number} temp - Max air temperature (°C)
 * @param {number} wind - Max wind speed (km/h)
 * @param {number} sqm - Building floor area (m²)
 * @param {number} floors - Number of floors
 * @returns {object} { solar_kwh, efficiency_pct, ... }
 */
export function calculateSolarDay(ghi_daily, temp, wind, sqm, floors) {
  if (!ghi_daily || ghi_daily <= 0) return { solar_kwh: 0, efficiency_pct: 0 }

  // Estimate DNI/DHI from daily GHI
  const dniVal = ghi_daily * 0.55
  const dhiVal = ghi_daily * 0.25

  // POA using daily values
  const poa = dhiVal + dniVal * SOLAR_CONSTANTS.COS_ZENITH + ghi_daily * SOLAR_CONSTANTS.ALBEDO * 0.5

  // For daily calculation, use average daytime irradiance
  const poa_wm2 = (poa * 1000) / SOLAR_CONSTANTS.DAYTIME_HOURS

  // Cell temperature
  const windFactored = Math.max(wind, 0.1)
  const cell_temperature = temp + ((SOLAR_CONSTANTS.NOCT - 20) / 800) * poa_wm2 / (5.7 + 3.8 * windFactored / 9.5)

  // Efficiency
  const eta_eff = Math.max(SOLAR_CONSTANTS.ETA_REF * (1 + SOLAR_CONSTANTS.GAMMA * (cell_temperature - 25)), 0.01)

  // Panels
  const roof_area = sqm / Math.max(floors, 1)
  const usable_roof = roof_area * SOLAR_CONSTANTS.SUITABILITY
  const n_panels = Math.max(Math.floor((usable_roof * SOLAR_CONSTANTS.GCR) / SOLAR_CONSTANTS.PANEL_AREA), 0)

  // Daily energy
  const e_panel = poa * SOLAR_CONSTANTS.PANEL_AREA * eta_eff * SOLAR_CONSTANTS.PR
  const solar_kwh = Math.max(n_panels * e_panel, 0)

  return {
    solar_kwh: parseFloat(solar_kwh.toFixed(2)),
    efficiency_pct: parseFloat((eta_eff * 100).toFixed(1)),
    cell_temperature_c: parseFloat(cell_temperature.toFixed(1)),
  }
}

/**
 * Calculate net grid energy and costs
 * @param {number} demand_kwh - Predicted demand from XGBoost
 * @param {number} solar_kwh - Solar generation
 * @param {number} tariff - Tariff ($/kWh)
 * @returns {object} { net_grid_kwh, net_grid_cost, solar_savings, solar_cost_avoided }
 */
export function calculateNetGrid(demand_kwh, solar_kwh, tariff) {
  const net_grid_kwh = Math.max(demand_kwh - solar_kwh, 0)
  const net_grid_cost = net_grid_kwh * tariff
  const solar_savings = solar_kwh * tariff

  return {
    net_grid_kwh: parseFloat(net_grid_kwh.toFixed(2)),
    net_grid_cost: parseFloat(net_grid_cost.toFixed(2)),
    solar_savings: parseFloat(solar_savings.toFixed(2)),
    solar_offset_pct: demand_kwh > 0 ? parseFloat(((solar_kwh / demand_kwh) * 100).toFixed(1)) : 0,
  }
}
