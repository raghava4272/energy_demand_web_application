# Legacy model artifacts

Files in this directory are retained for provenance and are not loaded by the web runtime. Each subdirectory should document its source, target, features, and training version before reuse.

- `source-artifacts/fusion_weights.pkl` is the original single-pair joblib
  dictionary superseded by the recovered size-stratified weights.
- `source-artifacts/scaler_30_inputs_unverified.pkl` is the quarantined scaler
  superseded by the validated 27-input training scaler.
- `source-artifacts/category_encoder_runtime_reconstructed.pkl` is the earlier
  handwritten runtime encoder superseded by the fitted training encoder.

Model A and its experimental variants are intentionally excluded from the
active repository. They remain available in the pre-migration backup.
