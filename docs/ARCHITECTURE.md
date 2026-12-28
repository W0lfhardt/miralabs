# Mira — architecture (public summary)

*This is a deliberately high-level summary written for the public showcase.
Deployment details, infrastructure layout and operational procedures are not
part of it.*

## Overview

Mira is organised around a simple separation: **learning** happens offline,
under measurement; **answering** happens online, using only methods that have
already been proven.

```
        ┌─────────────┐   exercise families    ┌──────────────┐
        │   Teacher   │ ─────────────────────► │   Learning   │
        │ (generator  │   generated code runs  │    core      │
        │  + oracle)  │   in a sandbox         │  (induction, │
        └─────────────┘                        │  validation) │
                                               └──────┬───────┘
                                          sealed exams,│ measured adoption
                                          calibrated   ▼
                                               ┌──────────────┐
                                               │   Answering  │ ──► answer,
                                               │              │     reserve,
                                               └──────────────┘     or abstention
```

## Components

- **Learning core** — the heart of the system. It receives exercise families
  (a generator plus an oracle), induces a method by program synthesis,
  cross-validates it on cases never used for induction, and promotes it only
  after a sealed examination shows a significant measured gain. Every refusal
  and every failure is logged in an error notebook that feeds back into what
  gets practised next.
- **Sandbox** — all teacher-generated code executes in an isolated container:
  no network, read-only filesystem, unprivileged user, hard CPU/memory/process
  limits and a global timeout. Nothing generated is ever executed on the host.
- **Dialogue** — Mira's own language layer (pattern and guide based, no
  general-purpose LLM) routes a request to the right skill and phrases the
  outcome — an answer with its justification, an answer with reserve, or a
  motivated abstention.
- **Memory** — a local embedding encoder and a personal-memory store, kept
  strictly separate from the learning core: what Mira *knows about her user*
  never leaks into what she is *examined on*.
- **Guardian** — remote agents (including AI assistants) never act on the host
  directly. Host actions require a single-use code entered by the owner, open
  a short, scoped session, and are logged.
- **Genesis (upstream, not a component)** — Mira descends from a private
  research line on recursive self-improvement and on optimising the core's
  learning recipes. It runs alongside the production system, in its own
  private repository; nothing of it executes in the answering path, and what
  reaches the core from that research must pass the core's own gates and
  sealed examinations. See [`HOW-IT-WORKS.md`](HOW-IT-WORKS.md).
- **Partitioning** — exposed services run in hardened, unprivileged
  containers, each mounting only the data it needs and holding no secrets it
  does not own. A compromised peripheral service should yield nothing of
  value.

## The measurement discipline

- Examinations are generated in advance, **sealed by hash**, and never used
  for tuning — only for verdicts.
- Adoption rule: a candidate method replaces the current one only on a
  statistically significant improvement (paired test, 95% CI).
- Abstention is calibrated, not improvised: confidence thresholds are set by
  cross-validation against a strict precision target, with a separate,
  clearly-labelled "with reserve" channel below it.
- Commit messages record the measurements that justify each change, so the
  history reads as a lab notebook, not just a changelog.

## What is intentionally not here

The production repository also contains deployment automation, operational
runbooks, sealed evaluation sets, personal data stores and integrations with
private accounts. None of that belongs in a portfolio, and none of it is
mirrored into this showcase.
