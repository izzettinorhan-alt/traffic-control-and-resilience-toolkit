# Traffic Control and Resilience Toolkit — v0.11 candidate
Orhan Engineering Labs / İzzettin Orhan

Python 3.12 standard-library modules. No third-party packages required.
See README.md and manuscript laboratories for invocation and expected
accounting. Restart each standalone process to reset initial state.
The tests include deterministic and seeded finite traces, real local thread
contention, actual local SQLite behavior, actual asyncio synchronization,
and an actual loopback HTTP contention experiment. Other models are serial
or scripted. No production implementation, distributed correctness,
throughput, latency or real broker claim follows from these experiments.

For loopback tests, ensure local bind permission, finite timeouts and no
external target. Use isolated local state. Do not run tests against an
external service.
