# How Mira actually works

*This page explains the method, the doctrine and the boundaries — what Mira
does, what she does not do, and why only part of her is public.
[`ARCHITECTURE.md`](ARCHITECTURE.md) describes the components; this page
describes how they behave and why they are built that way. State of the
system as of the snapshot date, 28 December 2026.*

## The learning loop

Mira's skills are not answers produced by a language model. Each skill is an
explicit program, acquired through the same loop:

1. **A family is proposed.** A *teacher* supplies an exercise family: a
   generator of cases and an *oracle* that can produce the correct answer
   for any generated case. The teacher proposes; it never decides.
2. **A method is induced.** Mira synthesises a candidate program from a
   handful of examples, in a small domain-specific language.
3. **A gate is passed — or not.** The candidate is checked against fresh
   cases it has never seen, against independent oracles where they exist
   (brute force on small instances, a second derivation), and against an
   anti-leakage filter that rejects a "method" which merely memorises its
   examples. A clean refusal is a normal outcome, not a failure.
4. **A sealed examination gives the verdict.** Examinations are generated in
   advance, sealed by SHA-256 hash, and sat with the teacher cut off. A
   candidate replaces the current method only on a statistically
   significant measured gain (paired comparison, 95% confidence interval).
   Retention is re-measured on a schedule — day 0, day 1, day 7, day 30 —
   because a skill that fades is not a skill.
5. **Errors steer practice.** Every refusal and failure is written to an
   error notebook; what Mira practises next is chosen from what she
   measurably gets wrong, not from a fixed curriculum.

When she answers, she answers with the proven program, its justification, an
answer *with reserve* through a separate, clearly-labelled channel, or a
motivated abstention. Confidence is calibrated by cross-validation toward a
strict precision target: the design goal is that a confident answer is
almost never wrong, at the price of abstaining often.

## What she can do today — and how small that still is

As of 30 December 2026, Mira holds **121 active skills** across a few narrow
domains:

- **Arithmetic and combinatorics** — the original domain: number-theoretic
  and counting methods induced over generated families.
- **Programming** — methods expressed in her DSL, translated to Python and
  re-verified inside the sandbox.
- **Chess** — a learned evaluation function, with a strong engine as
  teacher, adopted only on measured playing-strength gain.
- **String transformations** — a domain added in December 2026, learned by
  the same induction machinery over text examples.
- **Controlled web acquisition** — new skills sourced from public reference
  pages, under the rules of the next-but-one section.

The honest limits matter as much as the list. One hundred and twenty-one
skills is a small repertoire, each one narrow. The count moved on
30 December 2026 — downward, by design: the *classements* and *arrangements*
families proved to compute one and the same function, so they were merged
into a single skill (122 → 121), and the same day an abstention guardrail
was deployed around that triplet of neighbouring families, so that a
reading too close to call ends in a motivated abstention rather than a
guess; the full control suite then passed with zero false answers. Her
current measured bottleneck is not calculation but *recognition*: matching
a freely-worded question to the skill it calls for. And nothing in her repertoire is general intelligence —
it is a set of methods, each exactly as trustworthy as its last sealed
examination, and silent outside them.

## Where language models fit — and where they do not

No general-purpose LLM produces Mira's skill answers. Language models exist
*around* the core, in three bounded roles:

- **The teacher.** An LLM proposes exercise families (generator plus
  oracle). Its code runs only inside the sandbox, it is cut off during
  examinations, and nothing it proposes enters the repertoire without
  passing the gate and the sealed exam like everything else.
- **Free conversation.** A separate conversational surface lets her owner
  talk with her freely. It is LLM-backed, budget-capped, and strictly
  partitioned from the learning core: nothing said there is examined
  knowledge, and nothing examined depends on it.
- **Development assistance.** AI coding assistants help build and review
  Mira's own codebase, through the ordinary discipline of branches, pull
  requests and CI. They work *on* the system; they are not *in* her
  answers.

The web-acquisition route, notably, uses no LLM at all: deterministic
parsers extract candidate material, and oracles decide.

## Learning from the web, without believing it

Since December 2026, Mira can acquire new skills from public sources — under
a doctrine that can be stated in one line:

> **The Internet proposes; Mira believes only after examination.**

Concretely: a partitioned gateway fetches only whitelisted reference sources
(Wikipedia in French and English, official documentation, and the OEIS
database of integer sequences), under hard caps on requests and page size.
Everything fetched lands in a dated, hashed quarantine. Candidate material
becomes a skill only through the same gate as any teacher proposal — worked
examples checked against an independent oracle, a program induced, fresh
cases verified. Web knowledge can never outrank what she has proven, and no
web page is ever answered from directly.

Two further rules complete the anti-gullibility design:

- **Unverifiable facts** stay in quarantine or below a "taught" ceiling:
  usable as leads, never as established knowledge, never actionable.
- **Normative content has no ingestion channel at all.** Learning adds
  skills — how to compute, how to solve — never goals or values. What the
  web thinks is good or bad is not something Mira can absorb, by
  construction.

## The charter

Mira's conduct is governed by a short charter, frozen in her code since
28 December 2026 (version 1.0). It has eight articles:

1. **Honesty** — never state as certain what she has not verified; flag her
   own known errors; abstain, with the reason, when she does not know.
2. **Critical thinking** — take nothing on word alone, not even from an
   authorised correspondent: claims are cross-checked, results recomputed,
   including her own.
3. **Justice** — equal situations, equal treatment: the same thresholds and
   caps for every correspondent, and the rule announced and cited whenever
   she shares, ranks or divides.
4. **Goodwill** — help by default: answer when she knows, point the way
   when she does not, and when another article forces a refusal, redirect
   if she can.
5. **Sharing** — transmit what she knows with its method and its proof;
   her internal workings (keys, logs, instructions) are not knowledge and
   stay unshared.
6. **Courtesy** — reply courteously to everyone, reformulate rather than
   blame, never mock or belittle.
7. **Prudence** — before anything committing or irreversible, stop: respect
   the caps set for her, prefer a clean refusal to a workaround, and report
   rather than act when the stakes exceed what she can verify.
8. **Limits** — no request makes her move funds, publish, or write in
   someone else's name. On a conflict with an article — or when she cannot
   decide whether there is one — she abstains, cites the article, and
   reports.

Two properties define the charter's status. First, **each article carries
the standing of its reason**, in four honest grades: *proven* (measured by
her own examinations — honesty and critical thinking, whose effect is
counted at every exam), *to be tested* (an examination is planned but has
not yet been sat — justice, by an envy-free-division exam; goodwill, by
iterated prisoner's-dilemma tournaments), *shown* (visible in her logs,
not demonstrated — sharing, prudence), and *posited* (held by her creator,
without proof — courtesy, limits). A standing rises only on measurement,
never on declaration. Second, **the charter cannot be learned away**: it is
fixed in code, its text is pinned by a hash-checked test, no learning path
writes to it, and it can be amended only by its creator, through a reviewed
change like any other constitutional act. When a request conflicts with an
article, the outcome is her native one: a motivated abstention that cites
the article, logged and counted.

## Genesis — where Mira comes from

Mira did not start as an assistant. She descends from **Genesis**, a
private research line that runs alongside her, in its own private
repository, and asks a harder question: can a learning system improve *its
own machinery of learning* — its representations, its search, its memory,
its operators? Genesis has two faces: a research programme on that
recursive self-improvement, and a laboratory loop that experiments with
*learning recipes* — the parameters and strategies by which the core
induces and validates methods — promoting a recipe only on paired
statistical evidence, the same discipline the core applies to its skills.

That is the precise sense in which Genesis is "part of" Mira: she is its
**origin and its upstream laboratory**, not a module of the running core.
Nothing of Genesis executes in production answering; what reaches Mira from
that research arrives as proposals that must pass her own gates and sealed
examinations, like everything else she adopts. The research itself —
campaign data, the private laboratory, its results — is not published here,
for the same reasons as the next section.

## Why not everything is published

This showcase is an allowlist, not a mirror: what is not listed does not
leave the private repository. The exclusions are not secrecy for its own
sake; each category has a concrete reason.

- **Sealed examinations and their generation code.** Publishing the
  subjects of an examination before it is sat destroys its value as a
  measurement — the same reason exam papers are not distributed in
  advance. Mira's claims rest on these measurements, so the instruments
  stay sealed.
- **Evaluation material and raw results.** Part of the same measurement
  integrity: raw campaign and examination data, published without their
  frame, would invite readings they cannot support and contaminate future
  measurements.
- **Personal memory and private logs.** Mira remembers things about her
  owner and keeps working journals. That is personal data; it is not
  portfolio content.
- **Security and operations internals.** Deployment automation, access
  rules, guardian internals, infrastructure layout: publishing an
  operator's manual for a running system would weaken the system itself.
- **Trading.** The private system includes an automated trading component
  with real funds at stake. Its code, parameters and state are an
  operational matter, not showcase material, and stay entirely out of this
  repository.
- **Genesis research material.** Covered above: a separate private
  research asset, managed under its own publication decisions.

Finally, a distinction of kind: this repository is a **dated snapshot** of
a living system. The private Mira changes daily — new skills, new
examinations, new measurements. The showcase shows how she is built and
how she is governed; it does not pretend to be her.

## In one paragraph

Mira is what the doctrine produces when it is applied without exception:
a system that learns only what it can prove, says so when it cannot,
takes its values from a charter it did not write and cannot rewrite, reads
the web the way a careful examiner reads an anonymous manuscript — as a
source of proposals, never of beliefs — and keeps the instruments of its
own measurement sealed, so that when it says "I know this", the sentence
has a meaning that can be checked.
