# Validation gate

GitHub CI is the release gate for the deterministic CVNSS4.0 core.

The test suite verifies:

- embedded compressed rule payload can be decoded;
- canonical payload SHA-256 matches the generated audit-safe source data;
- 758 base rows;
- 336 patch entries;
- 56 ambiguity groups and 56 explicit canonical policies;
- 5 critical short-code collisions;
- zero silent reverse overwrite;
- known encode/decode round-trips;
- Needle-compatible training JSONL structure.

A neural `.cact` artifact should only be released after separate accuracy, latency, RAM and actual file-size measurements on the exported checkpoint.
