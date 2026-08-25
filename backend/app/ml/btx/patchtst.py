"""PatchTST v3 architecture and optional PyTorch runtime."""

import logging
import math
import os

from ...core.errors import PatchTSTRuntimeError


logger = logging.getLogger(__name__)
PATCHTST_ENABLED = os.getenv("ENABLE_PATCHTST", "1") == "1"

if PATCHTST_ENABLED:
    try:
        import torch
        import torch.nn as nn
        TORCH_AVAILABLE = True
    except (ImportError, OSError):
        torch = None
        nn = None
        TORCH_AVAILABLE = False
        logger.warning("PyTorch unavailable; using the XGBoost-only fallback")
else:
    torch = None
    nn = None
    TORCH_AVAILABLE = False


if TORCH_AVAILABLE:
    class PatchEmbedding(nn.Module):
        def __init__(self, patch_len, stride, in_channels, d_model, dropout=0.1):
            super().__init__()
            self.patch_len = patch_len
            self.stride = stride
            self.proj = nn.Linear(patch_len * in_channels, d_model)
            self.dropout = nn.Dropout(dropout)

        def forward(self, values):
            batch, _, channels = values.shape
            patches = []
            for index in range(0, values.shape[1] - self.patch_len + 1, self.stride):
                patch = values[:, index:index + self.patch_len, :]
                patches.append(patch.reshape(batch, self.patch_len * channels))
            return self.dropout(self.proj(torch.stack(patches, dim=1)))


    class PatchTSTv3(nn.Module):
        def __init__(self, in_channels=30, patch_len=24, stride=12,
                     lookback=168, horizon=1, n_building_features=5,
                     d_model=256, n_heads=8, n_layers=4, d_ff=512,
                     dropout=0.1):
            super().__init__()
            patch_count = (lookback - patch_len) // stride + 1
            self.patch_embed = PatchEmbedding(
                patch_len, stride, in_channels, d_model, dropout,
            )
            self.building_proj = nn.Sequential(
                nn.Linear(n_building_features, d_model), nn.LayerNorm(d_model), nn.GELU(),
            )
            self.pos_embed = nn.Parameter(torch.zeros(1, patch_count + 1, d_model))
            nn.init.trunc_normal_(self.pos_embed, std=0.02)
            encoder_layer = nn.TransformerEncoderLayer(
                d_model=d_model, nhead=n_heads, dim_feedforward=d_ff,
                dropout=dropout, batch_first=True, norm_first=True,
            )
            self.transformer = nn.TransformerEncoder(
                encoder_layer, num_layers=n_layers, norm=nn.LayerNorm(d_model),
                enable_nested_tensor=False,
            )
            self.head = nn.Sequential(
                nn.Flatten(), nn.Linear((patch_count + 1) * d_model, 512),
                nn.GELU(), nn.Dropout(dropout), nn.Linear(512, 128),
                nn.GELU(), nn.Linear(128, horizon),
            )

        def forward(self, sequence, building_features):
            patches = self.patch_embed(sequence)
            building_token = self.building_proj(building_features).unsqueeze(1)
            encoded = torch.cat([building_token, patches], dim=1) + self.pos_embed
            return self.head(self.transformer(encoded))
else:
    PatchTSTv3 = None


def predict_patchtst(model, inputs, device: str = "cpu") -> float:
    """Run one validated PatchTST input bundle and return its log-density output."""

    if not TORCH_AVAILABLE or torch is None:
        raise PatchTSTRuntimeError(
            "PatchTST runtime is disabled or PyTorch is unavailable"
        )
    if model is None:
        raise PatchTSTRuntimeError("PatchTST checkpoint is not loaded")
    if inputs.sequence.shape != (1, 168, 30):
        raise PatchTSTRuntimeError(
            f"PatchTST sequence must have shape (1, 168, 30); got {inputs.sequence.shape}"
        )
    if inputs.building_token.shape != (1, 5):
        raise PatchTSTRuntimeError(
            "PatchTST building token must have shape (1, 5); "
            f"got {inputs.building_token.shape}"
        )

    sequence = torch.from_numpy(inputs.sequence).to(device)
    building_token = torch.from_numpy(inputs.building_token).to(device)
    try:
        with torch.no_grad():
            output = model(sequence, building_token)
        if output.numel() != 1:
            raise PatchTSTRuntimeError(
                f"PatchTST must return one scalar; got shape {tuple(output.shape)}"
            )
        prediction = float(output.item())
    except PatchTSTRuntimeError:
        raise
    except Exception as exc:
        raise PatchTSTRuntimeError(f"PatchTST inference failed: {exc}") from exc
    if not math.isfinite(prediction):
        raise PatchTSTRuntimeError("PatchTST returned a non-finite prediction")
    return prediction
