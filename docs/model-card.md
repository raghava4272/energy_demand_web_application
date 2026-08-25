# EnergyAI model card

## Retired Model A

The former 46-feature planning XGBoost and its experimental variants are not
packaged or loaded. `/predict` is retained only as an HTTP 410 compatibility
route. Original artifacts remain recoverable from the pre-migration backup.

## BTX package

- Package: `models/btx-v3/`
- XGBoost feature count: 36
- PatchTST checkpoint input width: 30 channels
- Lookback: 168 hours
- Current package status: fusion ready

The v3 package manifest adopts the recovered production contract. It records
the exact 36-feature XGBoost order, fitted category encoder, 27 scaled PatchTST
inputs, three standardized-consumption lag channels, checkpoint shapes,
size-stratified fusion weights, feature units, timezone rules, and golden raw
and standardized examples. Backend startup validates this contract before
route modules load.

### PatchTST activation status

All PatchTST model and preprocessing artifacts are validated. The production
builder retrieves 336 continuous meter hours, requires exactly aligned weather,
derives calendar features in the site timezone, scales the recovered 27 inputs,
constructs three lags from standardized consumption, and returns the exact
`168 × 30` sequence plus standardized five-value building token. It reproduces
the golden sequence and checkpoint prediction within numerical tolerance.

`ENABLE_PATCHTST=1` is now the default and safely loads and executes the
checkpoint. The public live forecast is connected to the meter-history and
aligned-weather path without changing the UI. It uses fusion when its complete
runtime contract is available and returns an explicit XGBoost fallback reason
when history, weather, or a PatchTST artifact is unavailable.

The active fusion threshold is `19,044.9 m²`. Large buildings use XGBoost /
PatchTST weights `0.1826 / 0.8174`; other buildings use `0.4941 / 0.5059`.
Fusion occurs on the log-density scale before the inverse target transform.

The monthly route reuses this same one-hour prediction boundary for all 720
recursive steps. A complete real meter-history window permits PatchTST fusion
throughout the rollout as predicted demand and target-hour weather are appended
to the rolling windows. The three visible lag fields alone use an explicitly
reported XGBoost approximation and are not represented as a fused result.

When a complete 336-hour meter window is present, the monthly hourly profile is
scaled to a transparent energy calibration: 20% raw recursive BTX total and 80%
of the recent hourly mean projected over 720 hours. Responses expose
`raw_model_total_kwh`, `history_anchor_total_kwh`, and `calibration_method`.
No calibration is applied to three-lag fallback forecasts. See
[`validation.md`](validation.md) for the measured four-building audit and its
limitations.

The active category encoder is the recovered fitted training encoder with 16
primary and 101 subcategory values. The earlier runtime-reconstructed encoder,
30-input scaler, and global fusion weights are retained under `models/legacy/`
for provenance and are not loaded by the application.
