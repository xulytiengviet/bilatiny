"""Model-size planning helpers."""

def theoretical_weight_mb(parameters: int = 45_000_000, bits_per_weight: float = 2.0) -> float:
    return parameters * bits_per_weight / 8 / 1_000_000

def size_budget(parameters: int = 45_000_000) -> dict:
    return {"parameters": parameters, "fp16_mb": theoretical_weight_mb(parameters, 16), "int8_mb": theoretical_weight_mb(parameters, 8), "int4_mb": theoretical_weight_mb(parameters, 4), "int2_raw_mb": theoretical_weight_mb(parameters, 2), "target_archive_mb": 14, "note": "14 MB is a deployment target; exact output depends on the Needle/Cactus quantization map and engine version."}
