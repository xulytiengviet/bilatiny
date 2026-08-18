"""Policy-gated action loop for BILATiny.

The neural model proposes structured function calls. This module deliberately keeps
execution outside the model so every action passes through schema validation,
confidence handling, permission/policy checks and (when required) human confirmation.
"""
from __future__ import annotations

import inspect
import json
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Union, get_args, get_origin


RiskLevel = str
ConfirmationCallback = Callable[[Dict[str, Any], "ToolSpec", str], bool]


def _annotation_schema(annotation: Any) -> Dict[str, Any]:
    if annotation is inspect.Signature.empty or annotation is Any:
        return {}
    origin = get_origin(annotation)
    args = get_args(annotation)
    if origin is Union:
        non_none = [item for item in args if item is not type(None)]
        if len(non_none) == 1:
            return _annotation_schema(non_none[0])
        return {"anyOf": [_annotation_schema(item) for item in non_none]}
    if origin in (list, List, Sequence):
        item = _annotation_schema(args[0]) if args else {}
        return {"type": "array", "items": item}
    if origin in (dict, Dict, Mapping):
        return {"type": "object"}
    if annotation is str:
        return {"type": "string"}
    if annotation is bool:
        return {"type": "boolean"}
    if annotation is int:
        return {"type": "integer"}
    if annotation is float:
        return {"type": "number"}
    return {}


def schema_from_callable(fn: Callable[..., Any]) -> Dict[str, Any]:
    """Create a strict JSON-object schema from a Python function signature."""
    signature = inspect.signature(fn)
    properties: Dict[str, Any] = {}
    required: List[str] = []
    for name, parameter in signature.parameters.items():
        if parameter.kind in (parameter.VAR_POSITIONAL, parameter.VAR_KEYWORD):
            raise TypeError("BILATiny action tools may not use *args or **kwargs")
        properties[name] = _annotation_schema(parameter.annotation)
        if parameter.default is inspect.Signature.empty:
            required.append(name)
    return {
        "type": "object",
        "properties": properties,
        "required": required,
        "additionalProperties": False,
    }


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    parameters: Dict[str, Any]
    handler: Callable[..., Any] = field(repr=False, compare=False)
    risk: RiskLevel = "low"
    permission: Optional[str] = None
    require_confirmation: bool = False

    def needle_schema(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters,
        }


def action_tool(
    *,
    name: Optional[str] = None,
    description: Optional[str] = None,
    parameters: Optional[Dict[str, Any]] = None,
    risk: RiskLevel = "low",
    permission: Optional[str] = None,
    require_confirmation: bool = False,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Decorate a Python function as an executable BILATiny action tool."""
    def decorate(fn: Callable[..., Any]) -> Callable[..., Any]:
        spec = ToolSpec(
            name=name or fn.__name__,
            description=description or (inspect.getdoc(fn) or fn.__name__),
            parameters=parameters or schema_from_callable(fn),
            handler=fn,
            risk=risk,
            permission=permission,
            require_confirmation=require_confirmation,
        )
        setattr(fn, "_bilatiny_tool", spec)
        return fn
    return decorate


class ToolRegistry:
    """Runtime catalogue separating model-visible schemas from executable handlers."""
    def __init__(self, tools: Optional[Iterable[Union[ToolSpec, Callable[..., Any]]]] = None):
        self._tools: Dict[str, ToolSpec] = {}
        for tool in tools or []:
            self.register(tool)

    def register(self, tool: Union[ToolSpec, Callable[..., Any]]) -> ToolSpec:
        if isinstance(tool, ToolSpec):
            spec = tool
        elif callable(tool):
            spec = getattr(tool, "_bilatiny_tool", None)
            if spec is None:
                spec = ToolSpec(
                    name=tool.__name__,
                    description=inspect.getdoc(tool) or tool.__name__,
                    parameters=schema_from_callable(tool),
                    handler=tool,
                )
        else:
            raise TypeError("tool must be ToolSpec or callable")
        if spec.name in self._tools:
            raise ValueError("duplicate tool name: %s" % spec.name)
        if spec.risk not in {"low", "medium", "high", "critical"}:
            raise ValueError("invalid risk level for %s: %s" % (spec.name, spec.risk))
        self._tools[spec.name] = spec
        return spec

    def get(self, name: str) -> Optional[ToolSpec]:
        return self._tools.get(name)

    def schemas(self) -> List[Dict[str, Any]]:
        return [spec.needle_schema() for spec in self._tools.values()]

    def names(self) -> List[str]:
        return list(self._tools)


@dataclass(frozen=True)
class PolicyDecision:
    action: str  # allow | confirm | deny
    reason: str


class PolicyEngine:
    """Small deterministic policy layer placed between AI output and executors."""
    def __init__(self, confirm_medium: bool = False, allow_critical: bool = False):
        self.confirm_medium = confirm_medium
        self.allow_critical = allow_critical

    def evaluate(self, tool: ToolSpec, granted_permissions: Set[str]) -> PolicyDecision:
        if tool.permission and tool.permission not in granted_permissions:
            return PolicyDecision("deny", "missing permission: %s" % tool.permission)
        if tool.risk == "critical" and not self.allow_critical:
            return PolicyDecision("deny", "critical actions are disabled by policy")
        if tool.risk == "high":
            return PolicyDecision("confirm", "high-risk action requires confirmation")
        if tool.risk == "medium" and self.confirm_medium:
            return PolicyDecision("confirm", "medium-risk action requires confirmation")
        if tool.require_confirmation:
            return PolicyDecision("confirm", "tool explicitly requires confirmation")
        return PolicyDecision("allow", "policy allows this action")


@dataclass
class LoopEvent:
    iteration: int
    stage: str
    status: str
    detail: str = ""
    call: Optional[Dict[str, Any]] = None
    result: Any = None


@dataclass
class ActionLoopResult:
    status: str
    iterations: int
    results: List[Any]
    events: List[LoopEvent]
    final: Optional[Dict[str, Any]] = None
    pending: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "iterations": self.iterations,
            "results": self.results,
            "events": [asdict(event) for event in self.events],
            "final": self.final,
            "pending": self.pending,
        }


def _type_ok(value: Any, expected: str) -> bool:
    if expected == "string":
        return isinstance(value, str)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "array":
        return isinstance(value, list)
    if expected == "object":
        return isinstance(value, dict)
    if expected == "null":
        return value is None
    return True


def _validate_value(value: Any, schema: Dict[str, Any], path: str) -> List[str]:
    errors: List[str] = []
    if "anyOf" in schema:
        alternatives = schema.get("anyOf") or []
        if alternatives and not any(not _validate_value(value, alt, path) for alt in alternatives):
            errors.append("%s does not match any allowed schema" % path)
        return errors
    expected = schema.get("type")
    if expected and not _type_ok(value, expected):
        return ["%s must be %s" % (path, expected)]
    if "enum" in schema and value not in schema["enum"]:
        errors.append("%s must be one of %r" % (path, schema["enum"]))
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append("%s must be >= %s" % (path, schema["minimum"]))
        if "maximum" in schema and value > schema["maximum"]:
            errors.append("%s must be <= %s" % (path, schema["maximum"]))
    if isinstance(value, list) and isinstance(schema.get("items"), dict):
        for index, item in enumerate(value):
            errors.extend(_validate_value(item, schema["items"], "%s[%d]" % (path, index)))
    return errors


def validate_arguments(schema: Dict[str, Any], arguments: Any) -> List[str]:
    """Validate the JSON-schema subset used by BILATiny tool contracts."""
    if not isinstance(arguments, dict):
        return ["arguments must be an object"]
    properties = schema.get("properties") or {}
    required = schema.get("required") or []
    errors = ["missing required argument: %s" % name for name in required if name not in arguments]
    extras = [name for name in arguments if name not in properties]
    if extras and schema.get("additionalProperties") is not True:
        errors.append("unexpected arguments: %s" % ", ".join(sorted(extras)))
    for name, value in arguments.items():
        if name in properties:
            errors.extend(_validate_value(value, properties[name], "arguments.%s" % name))
    return errors


class ActionLoop:
    """Execute the safe action-translation loop around a proposal-only planner.

    Planner contract: ``complete(text) -> envelope`` where the envelope follows
    Needle's structured response shape and may contain ``function_calls``.
    """
    def __init__(
        self,
        planner: Any,
        registry: ToolRegistry,
        policy: Optional[PolicyEngine] = None,
        min_confidence: float = 0.55,
    ):
        self.planner = planner
        self.registry = registry
        self.policy = policy or PolicyEngine()
        self.min_confidence = min_confidence

    def run(
        self,
        task: str,
        *,
        max_iterations: int = 8,
        max_new_tokens: int = 256,
        granted_permissions: Optional[Iterable[str]] = None,
        confirmation: Optional[ConfirmationCallback] = None,
        reset: bool = True,
    ) -> ActionLoopResult:
        permissions = set(granted_permissions or [])
        events: List[LoopEvent] = []
        executed: List[Any] = []
        if reset and hasattr(self.planner, "reset"):
            self.planner.reset()
        response = self.planner.complete(task, max_new_tokens=max_new_tokens)

        for iteration in range(1, max_iterations + 1):
            calls = response.get("function_calls") or []
            if response.get("type") != "call" or not calls:
                events.append(LoopEvent(iteration, "planner", "complete", "no further action requested"))
                return ActionLoopResult("completed", iteration, executed, events, final=response)

            confidence = response.get("confidence")
            if confidence is None:
                events.append(LoopEvent(iteration, "confidence", "unavailable", "confidence head unavailable; policy remains authoritative"))
            elif confidence < self.min_confidence:
                events.append(LoopEvent(iteration, "confidence", "below_threshold", "%.4f < %.4f" % (confidence, self.min_confidence)))
            else:
                events.append(LoopEvent(iteration, "confidence", "ok", "%.4f" % confidence))

            observations: List[Dict[str, Any]] = []
            pending: List[Dict[str, Any]] = []
            for raw_call in calls:
                call = {
                    "name": raw_call.get("name"),
                    "arguments": raw_call.get("arguments") or {},
                }
                tool = self.registry.get(str(call["name"]))
                if tool is None:
                    error = "unknown tool: %s" % call["name"]
                    events.append(LoopEvent(iteration, "schema", "deny", error, call=call))
                    observations.append({"tool": call["name"], "ok": False, "error": error})
                    continue

                errors = validate_arguments(tool.parameters, call["arguments"])
                if errors:
                    error = "; ".join(errors)
                    events.append(LoopEvent(iteration, "schema", "deny", error, call=call))
                    observations.append({"tool": tool.name, "ok": False, "error": error})
                    continue
                events.append(LoopEvent(iteration, "schema", "ok", "arguments validated", call=call))

                decision = self.policy.evaluate(tool, permissions)
                if decision.action == "deny":
                    events.append(LoopEvent(iteration, "policy", "deny", decision.reason, call=call))
                    observations.append({"tool": tool.name, "ok": False, "error": decision.reason})
                    continue

                needs_confirmation = decision.action == "confirm" or (
                    confidence is not None and confidence < self.min_confidence
                )
                if needs_confirmation:
                    reason = decision.reason if decision.action == "confirm" else "low model confidence"
                    if confirmation is None:
                        events.append(LoopEvent(iteration, "confirmation", "pending", reason, call=call))
                        pending.append({"call": call, "reason": reason, "risk": tool.risk})
                        continue
                    if not confirmation(call, tool, reason):
                        events.append(LoopEvent(iteration, "confirmation", "rejected", reason, call=call))
                        observations.append({"tool": tool.name, "ok": False, "error": "confirmation rejected"})
                        continue
                    events.append(LoopEvent(iteration, "confirmation", "approved", reason, call=call))

                try:
                    result = tool.handler(**call["arguments"])
                    executed.append(result)
                    observations.append({"tool": tool.name, "ok": True, "result": result})
                    events.append(LoopEvent(iteration, "executor", "ok", "tool executed", call=call, result=result))
                except Exception as exc:
                    error = "%s: %s" % (type(exc).__name__, exc)
                    observations.append({"tool": tool.name, "ok": False, "error": error})
                    events.append(LoopEvent(iteration, "executor", "error", error, call=call))

            if pending:
                return ActionLoopResult(
                    "awaiting_confirmation", iteration, executed, events,
                    final=response, pending=pending,
                )

            if not observations:
                return ActionLoopResult("stalled", iteration, executed, events, final=response)

            feedback = json.dumps(observations, ensure_ascii=False, default=str)
            events.append(LoopEvent(iteration, "feedback", "sent", "executor observations returned to planner"))
            response = self.planner.complete(feedback, max_new_tokens=max_new_tokens)

        events.append(LoopEvent(max_iterations, "loop", "max_iterations", "safety iteration limit reached"))
        return ActionLoopResult("max_iterations", max_iterations, executed, events, final=response)
