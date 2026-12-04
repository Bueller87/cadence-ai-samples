# Concepts teaching track specification

Status: experimental. This document defines the structure and teaching contract
for the `concepts/` top-level track. Existing Recipe specifications, including
the [recipe template system specification](../templates/SPEC-Recipe-Templates.md),
remain authoritative for `recipes/` and do not govern `concepts/` by
implication. No ADR is added while this track remains experimental; a later
decision to make the architecture permanent may trigger one.

## Purpose and Concepts versus Recipes

Concepts is a teaching track distinct from Recipes:

- **Concepts (`concepts/`):** Very small, numbered, independently runnable
  examples that start at a hello-world level and teach one idea at a time.
- **Recipes (`recipes/`):** Independently runnable, scenario-oriented samples
  that demonstrate complete workflow patterns.

In Concepts, teaching clarity and ease of reading take precedence over
configurability and extensibility.

## Open-ended topics

Topics under `concepts/` are open-ended. This specification does not enumerate
or restrict approved languages, frameworks, providers, or subject areas.

## Directory layout and numbered progression

Each topic uses the layout:

```text
concepts/<topic>/<NN-short-name>/
```

- Start each topic at `01-*` with the smallest practical runnable,
  hello-world-level example.
- Each subsequent numbered example introduces one clearly stated major idea
  beyond the previous example.

## Independent runnability and minimal surface area

- Every numbered example must be independently runnable on its own.
- Small, intentional duplication is preferred over a shared runtime helper
  layer whenever it keeps an example understandable in isolation.
- Configuration options, catalogs (`models.yaml`, `classifiers.yaml`),
  providers, external services, abstractions, and additional dependencies
  appear only when that numbered example specifically teaches them.
- Numbered Concept examples do **not** require unit tests or local-server test
  harnesses by default; add tests only when a specific example has non-trivial
  logic that genuinely warrants them.

## Per-example documentation and optional specifications

Every numbered example must include a concise `README.md` with these sections
in order:

1. `## Prerequisites` — exact prerequisites, either stated directly or linked
   to the shared local Cadence and domain-registration guidance in
   [Start local Cadence and register the domain](README.md#start-local-cadence-and-register-the-domain).
2. `## How It Works` — focused on the example's single teaching point,
   including a short code snippet showing where it happens and a direct link to
   the actual source file.
3. `## Running the Sample` — exact setup and run commands plus expected
   observations (such as the Cadence Web result and Activity history).
4. `## References` — concise links to relevant Cadence/SDK documentation and
   the example's source files (in reading order).
5. `## Next Sample` — included only when the next numbered example exists
   (consistent with the neighboring-link rule below).

A numbered example does **not** require its own `SPEC.md` by default. Add a
per-example specification only when the example's behavior is complex enough to
need a durable contract beyond this specification, its README, its source (and
any tests), and its approved GitHub Issue.

## Table-of-contents and neighboring-link maintenance

- **Table of contents (`README.md`):** Any change that adds, removes, renames,
  or moves a Concept example must update the [Examples](README.md#examples)
  table of contents in [README.md](README.md) in the same change. A new
  numbered example is incomplete until it appears in that table of contents.
- **Checked-in examples only:** [README.md](README.md) lists only checked-in
  examples. It must not contain a roadmap of proposed examples or imply that
  future implementation is approved.
- **Neighboring example links:** An example README links to the next numbered
  example only when that example exists. Any change that adds, removes,
  renames, or moves a numbered example must update all affected neighboring
  example README links (such as the preceding example's next-example link) in
  the same change.

These table-of-contents and neighboring-link rules are review requirements.
This track intentionally does not add a dedicated enforcement script here.

## Boundaries

- Concepts are not integrated into the Local Samples Explorer. The Explorer
  remains the Recipe Explorer unless separately approved work changes that
  boundary.
- Concepts do not use recipe template profiles, generators, manifests,
  `models.yaml`, or `classifiers.yaml` unless a specific numbered example
  explicitly teaches one of them.

## Approval and review requirements

- Every implementation example requires its own approved GitHub Issue.
  Specifications and README text do not authorize future implementation.
- Human review of teaching quality and source readability is required;
  automated checks alone cannot establish clarity.

## Non-goals

- Implementing runnable Concept examples under this specification alone.
- Reworking, moving, or simplifying existing Recipes or changing Recipe
  commands, behavior, or discovery.
- Defining a future Concepts roadmap or filing Issues for hypothetical
  examples.
- Adding model, provider, agent-framework, language, or compatibility catalogs.
- Integrating Concepts with the Local Samples Explorer, recipe templates,
  `models.yaml`, or `classifiers.yaml`.
- Adding shared runtime helpers, generators, manifests, or validation tooling.
- Requiring a colocated `SPEC.md` for every numbered example.
- Requiring unit tests or local-server test harnesses for every numbered
  example.
- Adding an ADR while the track remains experimental.
