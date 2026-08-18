# Action Loop Validation Gate

This temporary validation note exists to trigger pull-request CI against the standardized BILATiny 0.2 action loop.

The CI matrix must verify:

- Python 3.9 and 3.11 package installation;
- deterministic CVNSS4.0 audit/self-test;
- action-loop schema validation;
- permission denial;
- high-risk confirmation gating;
- executor feedback to the planner;
- `confidence=None` handling;
- action seed JSONL generation.

The generic action path is proposal-only at the neural boundary: Needle receives JSON schemas and BILATiny retains executable handlers in its own registry.
