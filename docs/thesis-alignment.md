# Thesis-alignment status

The intended thesis architecture is a size-stratified Bayesian fusion of XGBoost and PatchTST. The backend model package now satisfies the core numerical contract:

- the recovered 27-input scaler and fitted category encoder are validated;
- 336 continuous meter hours produce the exact 168 × 30 PatchTST sequence;
- the recovered checkpoint reproduces its golden prediction;
- fusion uses the documented small/medium and large-building weights.

The unchanged next-hour and next-month UI structure now uses the shared backend
predictor, stable building identity, stored meter history, aligned weather, and
the recovered fusion path. Weather normalization and solar calculations are
also consolidated behind backend services, with consistent hourly/daily units
and explicit provenance. Tariffs are honestly identified as dated regional
estimates rather than live utility prices.

The remaining production boundary is replacing process-local meter storage
with a persistent utility-meter or database adapter. A production tariff
provider would also be needed before rates can be labelled live.
