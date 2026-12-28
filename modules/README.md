# Module selection for the public showcase

This showcase presents a **filtered selection** of the private Mira
repository: only the paths on this allowlist are published, each publication
is preceded by a secret scan, and anything not listed here never leaves the
private repository.

## Selection criteria

A module is published only if it is:

1. **Representative** — it shows how Mira actually works (induction,
   validation, sandboxing, calibration), not boilerplate.
2. **Self-contained** — readable without the private infrastructure around it.
   The modules below are excerpts for reading: some import sibling modules of
   the private core that are not part of this selection.
3. **Clean** — no credentials, no personal data, no operational detail
   (hostnames, addresses, deployment paths), no evaluation content.

## Included in this snapshot (28 December 2026)

From `core/noyau/` of the private repository, at their state on `main` on the
snapshot date:

| Module | Why it represents Mira |
|---|---|
| `noyau/bac_a_sable.py` | The sandbox: network-less, read-only, resource-limited execution of generated code — the clearest single file in the project |
| `noyau/repondre.py` | Answering with justification, reserve, or calibrated abstention |
| `noyau/apprendre.py` | The induction engine: learning a method from examples, with routing between candidate solvers |
| `noyau/synthese.py` | Program synthesis primitives used by the induction engine |
| `noyau/dsl.py` | The small domain-specific language that induced programs are written in |
| `noyau/chaines.py` | Synthesis over strings: inducing text transformations from examples only |
| `noyau/mutation.py` | Generating training cases by mutation, validated by an oracle |
| `noyau/ciblage.py` | The error notebook turned into a targeted practice plan |
| `noyau/tests/test_repondre.py`, `test_chaines.py`, `test_mutation.py`, `test_ciblage.py` | Unit tests for the modules above — the testing discipline, without any examination material |

## Running the tests

Three of the published test files run standalone from this snapshot
(`test_chaines.py`, `test_ciblage.py`, `test_mutation.py` — plain
`python3 <file>`, no dependencies beyond the standard library), and the
showcase CI runs them on every push.

**`test_repondre.py` cannot run from this snapshot.** `repondre.py` — and
`apprendre.py`, which it imports — depend on private-core modules
(`perception`, `memoire`, `composer`) that are not part of this selection.
The file detects their absence at startup and stops with an explicit skip
message ("requires private-core modules not in this snapshot — see
modules/README.md") instead of an import traceback. It runs in the private
repository, where those modules exist.

## Hard exclusions (never published)

- Sealed examination material and any examination generation code —
  publishing them would destroy the integrity of Mira's measurements.
- Deployment and operations content (units, installers, runbooks,
  infrastructure layout) — an operator's manual for the private host.
- Any trading or financial component.
- Personal-memory code and any state, database, model or credential file.
- Security internals whose publication would weaken the running system
  (access lists, guardian secrets, network credentials). The guardian is
  described conceptually in [`docs/ARCHITECTURE.md`](../docs/ARCHITECTURE.md);
  its implementation and tests stay private because their concrete cases
  reference the private host's layout.

## Synchronisation

- **Current state:** manual, dated snapshots (see
  [`MAINTENANCE.md`](../MAINTENANCE.md)).
- **Planned:** export of the allowlisted paths only, on each merge to `main`
  of the private repository, committed to the showcase as a clean sync commit
  (no private history), gated by a secret scan before every sync — a finding
  blocks the sync and alerts the maintainer. This automation is not active
  yet.
- The showcase README and architecture summary are maintained in the showcase
  itself, so public wording never depends on private documentation.
