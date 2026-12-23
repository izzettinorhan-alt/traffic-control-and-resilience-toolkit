# Traffic Control and Resilience Toolkit — v1.0.0
Orhan Engineering Labs | İzzettin Orhan

Educational Python model accompanying BOOK66, not production middleware.
Requires Python 3.12; no external packages. Run from this directory:

    python3 queue_model.py
    python3 -m unittest discover -s tests -v

The model admits arrivals, then completes homogeneous jobs in discrete ticks.
Each JSON row accounts for offered, admitted, rejected, completed and
outstanding work. A bound limits pre-completion inventory. No real time,
network, concurrent execution, deadlines, retries or variable work costs.
Licensed under the MIT License (see LICENSE). This software is separate from the textbook.

## v0.02: Part I models

    python3 workload_model.py
    python3 deadline_model.py
    python3 tenant_model.py
    python3 -m unittest discover -s tests -v

Workload envelope is measured over complete ticks. Deadline model assumes
one FIFO worker, exact durations, non-preemptive work, deterministic time.
Tenant allocation assumes a batch-visible demand vector and interchangeable
work units. Borrowed surplus is allocated in fixed order; it is not a
long-term fairness guarantee. No real traffic, latency or CPU measurement.

## v0.03: Rate-window models

    python3 window_limiters.py
    python3 -m unittest discover -s tests -v

Four sequential unit-cost policy variants: aligned fixed window, exact
rolling log, weighted two-counter approximation, conservative two-counter.
Timestamps are nonnegative integer ticks with nondecreasing order. Exact
rolling interval is (t-W,t]. Replay measures true active accepted counts
independently of each policy's own state. The weighted counter intentionally
does not implement an exact rolling quota. No concurrent, distributed, or
durable enforcement is implemented.

## v0.04: Buckets and policy tournament

    python3 bucket_models.py
    python3 policy_tournament.py
    python3 -m unittest discover -s tests -v

Weighted token credit and complementary debt meter use exact Fraction
arithmetic; FIFO shaper predicts service completion using an ideal constant
service rate. The tournament compares seven fresh policies on five matched
unit-cost traces. Its true rolling counts are observations for policies
that do not promise that invariant. Shaper times are simulated, not real
latency. No production traffic or distributed-state claims.

## v0.05: Shared decision models

    python3 atomic_model.py
    python3 shared_quota.py
    python3 grant_ledger.py
    python3 -m unittest discover -s tests -v

Actual local threads and SQLite database transactions. The deliberate
check-then-act race is a negative control, not a usable quota implementation.
SQLite quota requires trusted epoch and operation identity, immutable cap and
single local database file; no expiry or cross-host replication. The
reservation ledger is sequential and in-memory. Closure is confirmed
settlement, not timer-driven lease expiration; no networked fencing or
partition recovery is implemented. Do not deploy as distributed middleware.

## v0.06: Regional and hierarchical policies

    python3 regional_policy.py
    python3 hierarchy_model.py
    python3 -m unittest discover -s tests -v

Regional model: static disjoint per-epoch normal allocations and optional
separately configured emergency budgets, usable after a normal-pool denial
only when disconnected. No budget reset on connectivity changes. Connectivity
is a synthetic flag, not a real network partition, and no cross-region
operation replay, state loss recovery, or failover fencing is modeled.

Hierarchy: fixed registry of already-authenticated principal IDs, tenant
membership and canonical routes; one local lock makes global/tenant/principal/
tenant-route checks and debits atomic. Unknown identities do not create
counters. Not an authentication or internet-facing security implementation.

## v0.07: Concurrency permits, queue budgets, fair scheduling

    python3 permit_pool.py
    python3 queue_budget.py
    python3 fair_queue.py
    python3 -m unittest discover -s tests -v

PermitPool: local lock, weighted all-or-nothing nonblocking acquire, owned
handle, idempotent close, context-manager cleanup. Thread tests keep admitted
handles live at a barrier; no remote cancellation or resource cleanup claim.

QueueBudget: deterministic identical-worker forecast, exact known durations,
deadline and separate waiting-record/byte caps. Projected starts and finishes
are not elapsed time. No preemption, cancellation, real workers, or upstream
queue model.

FairQueue: finite-batch DRR work accounting and strict configured priority,
per-class queue count caps. No measured latency, preemption, concurrent
dispatch, or network scheduler implementation.

### Overload and retry experiments (CH19–CH20)

Run `python3 shedding_model.py` and `python3 retry_budget.py` from this directory.
These are deterministic policy models: budget allocation over a finite batch, and
serial replay of scripted outcomes with a shared retry budget. No real traffic,
CPU measurement, network retry scheduler, distributed budget or idempotency
implementation is implied. Run `python3 -m unittest discover -s tests -v` for
the complete regression suite.

### Backpressure experiments (CH21–CH23)

From this directory run `python3 credit_channel.py`, `python3 prefetch_model.py`
and `python3 stream_fanout.py`. The first uses real asyncio queue suspension;
the other two are serial policy ledgers, not broker or streaming implementations.
No external networking, actual payload allocation, real service throughput or
durable message effects are established. Run the complete regression suite.

### Dependency propagation and adaptive control (CH24–CH26)

Run `python3 dependency_path.py`, `python3 adaptive_limit.py`, and
`python3 control_lag.py` from the toolkit directory. These are serial
accounting and synthetic feedback models, not RPC, live concurrency control,
or performance measurements. The lag experiment uses an invented latency
curve. Run the complete regression suite.

### Final integrated experiments (CH27–CH30)

- `python3 load_experiment.py`: deterministic open/closed arrivals.
- `python3 recovery_model.py`: capacity outage and queue expiry.
- `python3 rollout_gate.py`: scripted review decision.
- `python3 capstone.py`: serial tenant quotas, queues, rotating dispatch,
  deadline expiry and bounded scheduled retries.
- `python3 local_http_lab.py`: actual isolated loopback HTTP contention.
  No remote host, throughput benchmark, document conversion or production service.

Run the complete suite from this directory:
`python3 -m unittest discover -s tests -v`.
See TECHNICAL_NOTES.md for scope. The software is distributed under the MIT License; it is not a production traffic controller.

## Verify an extracted release

On Linux use `sha256sum -c SHA256SUMS.txt` from the extracted directory. On PowerShell, use `Get-FileHash -Algorithm SHA256` for files and compare to the listed hashes.

