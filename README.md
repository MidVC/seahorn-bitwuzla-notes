# Research notes: a Bitwuzla backend for SeaHorn

Working notes from a URA project (Fall 2026). The project adds the
[Bitwuzla](https://bitwuzla.github.io) SMT solver as a backend for
[SeaHorn](https://github.com/seahorn/seahorn)'s bounded model checker,
behind SeaHorn's generic `solver::Solver` interface, and checks it against
the Z3 backend. The code is on the `bitwuzla-support` branch of
[MidVC/seahorn](https://github.com/MidVC/seahorn/tree/bitwuzla-support).

The notes are kept with
[better-than-fish](https://github.com/agurfinkel/better-than-fish): an AI
agent writes and maintains them while the author directs the work, so
that what was learned in one session carries over to the next.

## Where to start

[**Fall 2026 URA report and user guide**](URA_REPORT.md) covers the full
project, from building SeaHorn and replaying a counterexample to interpreting
the benchmark, reproducing the measurements and following open issues.

[OBS 2026-12-18] The six commits through
[`fb62b03e`](https://github.com/MidVC/seahorn/commit/fb62b03e468a0e9ca18a3ad8c29c34de7107fa87)
are on `bitwuzla-support` in [SeaHorn PR #618](https://github.com/seahorn/seahorn/pull/618).
Start with `weekly/2026-W51.md` for the findings and
`journal/2026-12/2026-12-18-phase-3-verification.md` for the exact build,
commands and limits. Step 3.7 remains a survey.

- **`sessions.md`**: one entry per working session, newest at the bottom.
  This is the quickest way to see where the project stands.
- **`journal/YYYY-MM/`**: dated entries, one per step or investigation,
  with the evidence.
- **`durable/`**: facts checked against the source code, with file and
  line references.
- **`loose-ends/parked.md`**: questions set aside, with enough context to
  pick them up again.
- **`results/`**: the raw tables behind the benchmark numbers.
- **`bench/`**: the scripts that ran the benchmark, and how to rerun it.
- **`scratch/`**: the verification scripts behind PR #618 and their inputs.
- **`BITWUZLA_SEAHORN_PLAN.md`**: the project plan. The step numbers in the
  notes come from it.
- **`OPEN_PROBLEMS.md`**: known problems, with links to the filed issues.
- **`CLAUDE.md`**: the conventions the agent follows for this project.

## Markers

Each claim starts with a marker that says how much to trust it:

| Marker | Meaning |
|---|---|
| `[FACT]` | Checked against source code, a paper or the docs; usually cited |
| `[EMP]` | Seen repeatedly; tied to specific versions |
| `[OBS date]` | Seen once, on that date |
| `[HYP]` | A working hypothesis, not yet tested |
| `[OPEN]` | A known unknown, also listed in `loose-ends/` |
| `[SUPERSEDED → note]` | Turned out wrong or out of date; the note says what replaced it |

Wrong claims are marked superseded, never deleted, so the history of what
changed and why stays readable.

## Paths

`seahorn/...` paths refer to the SeaHorn checkout, at the commit named
next to them. `URA/...` paths refer to the author's local workspace. Its
plan, open-problems list and `scratch/` scripts are copied here, as of
2026-12-21. Its logs, build trees and full test output are not.
