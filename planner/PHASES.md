# PHASES: how to split a large plan

Use this file when a plan has more than 12 tasks, or when a layer depends on a layer that is not proven yet. The planner writes the same files as before, plus a phase list. Plans with 12 tasks or fewer stay in one phase.

## Planner output for a phased plan
- SPEC.md: the whole game, with a short roadmap of the phases at the end.
- CONTRACT: a base file (rules that hold for all phases) and one slice per phase, in spec/contract/phase<N>.md. Each slice has about 80 lines or fewer.
- tasks.json: every task has "phase": N. The top-level "phases" list has, for each phase: id, name, result, contract (the slice path), manual_checks (a list).
- GAME_STATE.md: updated after each phase (see rule 15).

## Rules
1. Split by layer, in this order. Skip a layer that is empty. Merge small layers.
   - Foundation: names, values, data, remotes, state machine, loaders.
   - Content: catalog entries and variants that use interfaces that already exist.
   - Systems: logic that uses the content (progression, shop, items).
   - Presentation: client look, animation, sound.
   - Integration: full-run tests, guides.
2. A phase has 6 to 12 tasks. More than 12: split it. Fewer than 5: merge it with a neighbor.
3. Each phase has one result sentence ("After this phase, X works") and one gate. The gate is a set of test scripts that print PIPELINE_PASS, or a manual check list of 6 items or fewer when the phase is client-only.
4. Interfaces first. A new interface (module function, remote, attribute, Config name, folder name) goes into the earliest phase that needs it. Later phases add entries, not interfaces. If a later phase needs a new interface, move it to an earlier phase.
5. Names that cross a phase border are fixed by the foundation phase: all remotes, all attributes, all state strings, and every Config name that more than one phase reads. A later phase fixes only names that it alone uses.
6. A task sees the base contract and the slices up to its own phase. A slice lists names, interfaces, remote payloads and tests only.
7. A task has 3 output files or fewer, and each file has 300 lines or fewer. One owner per file. If a task is larger, split it.
8. Rework of an existing file is its own task. It goes first in its phase, it uses the strong pool, and no other task of that phase touches the file. Its description has a carry-over list: the behaviors that must stay, and the tests that must still pass.
9. A presentation phase changes no gameplay value and no server state. It reads attributes and remotes only.
10. Every server task ships its own test script. A client task has no test: put it in the phase manual checks. Test mode (PipelineTestMode) keeps old tests valid: new gates, such as lobby and ready, pass by themselves in test mode.
11. Order inside a phase: loaders and values first, then services, then tests. Tasks that do not depend on each other run in parallel.
12. Budget: model calls per phase are about tasks x 2.5 (retries included). Keep each phase inside one day of the strong pool's limits. If it does not fit, split the phase.
13. A phase never rewrites files of an earlier phase, except through rule 8.
14. Prefer one general variant that reads its entry (for example a Boss variant with a list of phases) to many variants that are almost the same.
15. After each phase, record in GAME_STATE.md: the result, the gate outcome, and the names added.
18. Each task has a gate test that fails if the new behavior of the task is missing. A test that also passes on the old behavior is not a gate. Test results from the built world are compared with the catalog entries, not with fixed numbers.

## Questions the planner asks before it splits
- Which feature areas does the plan add?
- Which current non-goals may the plan lift (remotes, saved data, sounds)?
- How large should it be? If the user does not say, the planner proposes a size.
- Build in phases, or in one run?

## Phase table (the planner fills this in)
| Phase | Name | Result | Gate | Tasks | Calls (estimate) |
|---|---|---|---|---|---|
