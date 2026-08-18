"""Neural planning adapters for BILATiny.

BILATiny treats Needle as a proposal engine. Generic action paths use
``Needle.complete()`` instead of ``Needle.run()`` so the model cannot execute a
hardware/software tool before BILATiny's schema, confidence and policy gates.
"""
from __future__ import annotations

from dataclasses import asdict
from typing import Any, Dict, Iterable, Optional, Union, Callable

from .action import ActionLoop, PolicyEngine, ToolRegistry, ToolSpec, action_tool
from .codec import codec


SYSTEM_PROMPT = """You are BILATiny, a tiny local action-translation model.
You are not a general chatbot and you do not claim that physical actions happened.
Your job is to map a clear user task or a task produced by a larger LLM into the
best declared function call with grounded arguments. Use only declared tools.
Return structured calls; the application will validate schema, confidence,
permissions and policy before any executor is allowed to run.
For CVNSS4.0 transformations, always use the deterministic CVNSS tools and never
invent mappings. When reverse decoding is ambiguous, inspect candidates and select
only a candidate supported by local context.
"""


@action_tool(description="Convert Vietnamese Quốc ngữ text to canonical CVNSS4.0.")
def encode_cvnss(text: str) -> Dict[str, str]:
    return codec.from_cqn(text)


@action_tool(description="Convert CVNSS4.0 text to the deterministic canonical Vietnamese reading.")
def decode_cvnss(text: str) -> Dict[str, str]:
    return codec.from_cvss(text)


@action_tool(description="Inspect one CVNSS4.0 word and expose ambiguity, candidates and collision status.")
def inspect_cvnss(word: str) -> Dict[str, Any]:
    return asdict(codec.inspect_word(word, "cvss"))


@action_tool(description="Return all valid Vietnamese candidates for one CVNSS4.0 word.")
def candidates_cvnss(word: str) -> Dict[str, Any]:
    return {"word": word, "candidates": list(codec.candidates_for_word(word, "cvss"))}


@action_tool(description="Select one valid Vietnamese candidate for an ambiguous CVNSS4.0 word using context.")
def resolve_ambiguity(word: str, context: str, candidate: str) -> Dict[str, Any]:
    valid = list(codec.candidates_for_word(word, "cvss"))
    if candidate not in valid:
        raise ValueError("candidate must be one of %r" % valid)
    return {"word": word, "context": context, "selected": candidate, "candidates": valid}


@action_tool(description="Return the embedded CVNSS4.0 rule-table audit summary.")
def audit_cvnss() -> Dict[str, Any]:
    return codec.audit()


CVNSS_TOOLS = [
    encode_cvnss,
    decode_cvnss,
    inspect_cvnss,
    candidates_cvnss,
    resolve_ambiguity,
    audit_cvnss,
]
# Backward-compatible name used by early BILATiny code.
TOOLS = CVNSS_TOOLS


class NeedleActionPlanner:
    """Proposal-only wrapper around Needle 2.

    Only JSON schemas are registered with Needle. Executable handlers stay in the
    BILATiny ToolRegistry and are therefore unreachable until the policy loop allows
    them.
    """
    def __init__(
        self,
        registry: ToolRegistry,
        weights: Optional[str] = None,
        system: str = SYSTEM_PROMPT,
        tool_index_path: Optional[str] = None,
    ):
        try:
            import needle
        except ImportError as exc:
            raise RuntimeError("Install cactus-needle: pip install cactus-needle") from exc
        self.agent = needle.Needle(
            tools=registry.schemas(),
            system=system,
            weights=weights,
            tool_index_path=tool_index_path,
        )

    def complete(self, text: str, max_new_tokens: int = 256) -> Dict[str, Any]:
        return self.agent.complete(text, max_new_tokens=max_new_tokens)

    def reset(self) -> None:
        self.agent.reset()


class BilaTinyActionAgent:
    """LLM/intent -> proposed call -> gates -> executor -> observation loop."""
    def __init__(
        self,
        tools: Iterable[Union[ToolSpec, Callable[..., Any]]],
        *,
        weights: Optional[str] = None,
        system: str = SYSTEM_PROMPT,
        policy: Optional[PolicyEngine] = None,
        min_confidence: float = 0.55,
        tool_index_path: Optional[str] = None,
    ):
        self.registry = ToolRegistry(tools)
        self.planner = NeedleActionPlanner(
            self.registry,
            weights=weights,
            system=system,
            tool_index_path=tool_index_path,
        )
        self.loop = ActionLoop(
            self.planner,
            self.registry,
            policy=policy,
            min_confidence=min_confidence,
        )

    def run(
        self,
        task: str,
        *,
        max_iterations: int = 8,
        max_new_tokens: int = 256,
        granted_permissions: Optional[Iterable[str]] = None,
        confirmation=None,
        reset: bool = True,
    ) -> Dict[str, Any]:
        return self.loop.run(
            task,
            max_iterations=max_iterations,
            max_new_tokens=max_new_tokens,
            granted_permissions=granted_permissions,
            confirmation=confirmation,
            reset=reset,
        ).to_dict()

    def reset(self) -> None:
        self.planner.reset()


class NeuralCVNSSCodec(BilaTinyActionAgent):
    """Compatibility facade: BILATiny action loop with CVNSS4.0 tools only."""
    def __init__(
        self,
        weights: Optional[str] = None,
        system: str = SYSTEM_PROMPT,
        min_confidence: float = 0.55,
    ):
        super().__init__(
            CVNSS_TOOLS,
            weights=weights,
            system=system,
            min_confidence=min_confidence,
        )
