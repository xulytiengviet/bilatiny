"""BILATiny SAN profile without vendoring the upstream Needle implementation."""
from __future__ import annotations

PROFILE = {
    "vocab_size": 8192,
    "d_model": 768,
    "num_heads": 12,
    "num_kv_heads": 6,
    "num_layers": 27,
    "engram_orders": (2, 3),
    "engram_layers": (2, 15),
    "mhc_lanes": 4,
}

def make_config(**overrides):
    """Return Needle's TransformerConfig with the BILATiny 45M-class SAN profile."""
    try:
        from needle.model.architecture import TransformerConfig
    except ImportError as exc:
        raise RuntimeError("Install the neural extra: pip install -e '.[neural]'") from exc
    values = dict(PROFILE); values.update(overrides)
    return TransformerConfig(**values)

def architecture_class():
    """Return the upstream SimpleAttentionNetwork class used for JAX training/export."""
    try:
        from needle.model.architecture import SimpleAttentionNetwork
    except ImportError as exc:
        raise RuntimeError("Install the neural extra: pip install -e '.[neural]'") from exc
    return SimpleAttentionNetwork
