# Project-Level Rules

> Project-specific specialisation and corrections. Loaded after `org.md` and
> `team.md` as strict-additive guidance.
> Populated by practices-discovery and the self-learning loop.
>
> Use sparingly: most teams don't need a project layer. Reach for it
> only when this specific project needs stable, durable guidance beyond the
> team practice (for example, package-specific release checks or an additional
> regression suite for a legacy component).

## Way of Working

<!-- Project-specific specialisation. Example: -->
<!-- This monorepo requires package-scoped branch names and a package owner -->
<!-- review in addition to the team's normal merge policy. -->
<!-- A project that merges into another branch than team.md names says so on its own line, read before team.md's: -->
<!-- - **Integration branch**: develop -->

## Walking Skeleton

<!-- Project-specific specialisation. Example: -->
<!-- The walking skeleton must exercise the legacy service adapter as well -->
<!-- as the new service boundary. -->

## Testing Posture

<!-- Project-specific specialisation. -->

## Guard Policy

<!-- Project-specific. Mode: strict, relaxed, or off. Strict here holds for every intent, whatever one person asks in chat; relaxed or off here applies to every intent whose policy came from its scope, unless the person sets another; changing this line changes it. A section under the retired Change Control heading, written by an earlier release, is still read. -->

## Deployment

<!-- Project-specific specialisation. -->

## Code Style

<!-- Project-specific specialisation. -->

## Tech Stack

<!-- Technology choices locked for this project. -->

## Decided

<!-- Decisions made in earlier stages that should not be re-asked. -->
<!-- Format: DECIDED: [decision] (Stage [slug], [date]) -->

## Scope Overrides

<!-- Custom scope rules for this project. -->

## Forbidden

<!-- Populated by practices-discovery affirmation gate. -->
<!-- Format: - NEVER [behavior] (affirmed [date]) -->
<!-- Example: - NEVER throw exceptions across service layer boundaries (affirmed 2026-05-17) -->

## Mandated

<!-- Populated by practices-discovery affirmation gate. -->
<!-- Format: - ALWAYS [behavior] (affirmed [date]) -->
<!-- Example: - ALWAYS use Result<T,E> for fallible operations in service layer (affirmed 2026-05-17) -->

- ALWAYS follow AI-DLC for all work in this repository. (affirmed 2026-12-04)

- ALWAYS use test-driven development (the superpowers test-driven-development skill) during Code Generation. (affirmed 2026-12-04)

- ALWAYS use systematic debugging (the superpowers systematic-debugging skill) for any bug before proposing a fix. (affirmed 2026-12-04)

- ALWAYS run an `/impeccable` critique of the chat UI before changing it. (affirmed 2026-12-04)

- ALWAYS ask the person before changing the Triage -> Policy -> Checker flow. (affirmed 2026-12-04)

- ALWAYS ask the person before changing any MCP tool's inputs or outputs. (affirmed 2026-12-04)

- ALWAYS keep a checklist that maps each mentor issue to the change made and the test that proves it is fixed. (affirmed 2026-12-04)

- ALWAYS run the local check script (pre-commit/pre-push hook) before every squash-merge into `main`, and stop the merge when it fails. (affirmed 2026-12-04)

- ALWAYS keep at least 80% line coverage on new and changed code. (affirmed 2026-12-04)

- ALWAYS prove the first unit end to end with `docker compose up` plus a scripted chat question that returns a grounded policy answer before later units start. (affirmed 2026-12-04)

## Corrections

<!-- Project-specific corrections from human feedback. -->
<!-- Format: NEVER/ALWAYS [behavior] (learned [date]) -->
