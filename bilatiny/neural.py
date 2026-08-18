"""Neural orchestration layer for the CVNSS4.0 reference codec."""
from __future__ import annotations
from dataclasses import asdict
from typing import Any, Dict, Optional
from .codec import codec

SYSTEM_PROMPT = """You are BILATiny, a Neural CVNSS4.0 Codec for edge devices.
Use deterministic tools for all transformations. Never invent CVNSS mappings.
When reverse decoding is ambiguous, inspect candidates and choose only a candidate
supported by the local context. Prefer auditability and structured outputs.
"""

def encode_cvnss(text: str) -> Dict[str, str]:
    """Convert Vietnamese Quốc ngữ text to canonical CVNSS4.0."""
    return codec.from_cqn(text)

def decode_cvnss(text: str) -> Dict[str, str]:
    """Convert CVNSS4.0 text to the deterministic canonical Vietnamese reading."""
    return codec.from_cvss(text)

def inspect_cvnss(word: str) -> Dict[str, Any]:
    """Inspect one CVNSS4.0 word and expose ambiguity, candidates and collision status."""
    return asdict(codec.inspect_word(word, "cvss"))

def candidates_cvnss(word: str) -> Dict[str, Any]:
    """Return all valid Vietnamese candidates for one CVNSS4.0 word."""
    return {"word": word, "candidates": list(codec.candidates_for_word(word, "cvss"))}

def resolve_ambiguity(word: str, context: str, candidate: str) -> Dict[str, Any]:
    """Select one valid Vietnamese candidate for an ambiguous CVNSS4.0 word using context."""
    valid = list(codec.candidates_for_word(word, "cvss"))
    if candidate not in valid:
        raise ValueError(f"candidate must be one of {valid!r}")
    return {"word": word, "context": context, "selected": candidate, "candidates": valid}

def audit_cvnss() -> Dict[str, Any]:
    """Return the embedded CVNSS4.0 rule-table audit summary."""
    return codec.audit()

TOOLS = [encode_cvnss, decode_cvnss, inspect_cvnss, candidates_cvnss, resolve_ambiguity, audit_cvnss]

class NeuralCVNSSCodec:
    """Hybrid neural + deterministic codec using Needle 2 as the neural substrate."""
    def __init__(self, weights: Optional[str] = None, system: str = SYSTEM_PROMPT):
        try:
            import needle
        except ImportError as exc:
            raise RuntimeError("Install cactus-needle: pip install cactus-needle") from exc
        self.agent = needle.Needle(tools=TOOLS, system=system, weights=weights)

    def run(self, prompt: str, max_steps: int = 8, max_new_tokens: int = 256) -> Dict[str, Any]:
        return self.agent.run(prompt, max_steps=max_steps, max_new_tokens=max_new_tokens)

    def reset(self) -> None:
        self.agent.reset()
