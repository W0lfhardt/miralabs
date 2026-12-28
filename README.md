# Mira — a learning assistant, built from scratch

Mira is a personal assistant written in **Python** that *learns* skills —
arithmetic, programming, chess and text transformations — instead of delegating them to a
general-purpose language model.

Where a typical assistant answers by prompting a large model, Mira induces an
explicit method from examples, validates it on cases it has never seen, and
answers only when its measured confidence justifies it. When it is not sure,
it says so.

> **About this repository.** Mira runs as a private system on private
> infrastructure and holds personal data, so the production repository stays
> private. This showcase is a **filtered, dated snapshot** (28 December 2026)
> of its architecture documentation and representative modules, selected by an
> explicit allowlist. Nothing operational (deployment, credentials, personal
> data, evaluation sets) is published here. Updates are manual for now; an
> automated, secret-scanned synchronisation is planned but not yet in place —
> see [`MAINTENANCE.md`](MAINTENANCE.md).

## Principles

1. **Learn, don't prompt.** For its own skills — calculation, code, chess —
   no general-purpose LLM produces the answer. A teacher proposes exercise
   families; Mira induces the method (program synthesis), then proves it on
   fresh cases.
2. **Measure before adopting.** A new method is adopted only when it shows a
   statistically significant gain on a sealed examination (paired comparison,
   95% confidence interval). Examinations are hash-locked and never used for
   tuning.
3. **Abstain when unsure.** Confidence is calibrated by cross-validation
   toward a strict precision target. Below the threshold, Mira abstains and
   explains why, instead of guessing.
4. **Execute nothing untrusted in the open.** Teacher-generated code runs in a
   network-less, read-only, resource-limited sandbox container.
5. **Least privilege everywhere.** Services are partitioned so that each one
   holds only what it needs; actions by remote agents on the host pass through
   a code-gated guardian.

## What you will find here

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — the components and how they
  fit together.
- [`docs/HOW-IT-WORKS.md`](docs/HOW-IT-WORKS.md) — how Mira actually works:
  the learning loop step by step, the charter that governs her conduct,
  where she comes from (Genesis), and why only part of her is published.
- [`modules/`](modules/) — representative modules from the private
  repository's learning core, with the selection criteria and the list of
  what was deliberately left out.

## Domains

| Domain | How Mira learns it |
|---|---|
| Arithmetic & combinatorics | Method induction over generated exercise families, validated on unseen cases |
| Programming | A small DSL, translated to Python and re-verified inside the sandbox |
| Chess | A learned evaluation (feature regression), with a strong engine as teacher; adopted only on measured playing-strength gain |
| Strings | Method induction over character-level text transformations, validated on unseen cases |

## Honest limits

Mira is a personal research system, not a product. Its skills are narrow and
each one is only as good as its last sealed examination. The interesting part
is not any single answer it gives — it is the discipline around *knowing*
whether an answer can be trusted.

## Author

Built and maintained by [Anthony Mets (W0lfhardt)](https://github.com/W0lfhardt),
with AI-assisted development attributed in commit history.

## License

[MIT](LICENSE)
