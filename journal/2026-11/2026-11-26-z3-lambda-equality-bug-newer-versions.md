# Z3's lambda-equality bug, checked on newer Z3 (filed as notes issue #1)

Issue: https://github.com/MidVC/seahorn-bitwuzla-notes/issues/1 (to be
reported to Z3 later). Versions:
- Z3 5.1.0 (Homebrew, published 2026-08-16, installed here 2026-09-30);
- Z3 5.4.1 (release, 2026-11-11);
- Z3 5.4.2 nightly (`a2cc0c78`, 2026-11-27).

The last two are official arm64 macOS builds from Z3's GitHub releases,
run from the session scratchpad and not linked into SeaHorn. Bitwuzla
0.9.1.

## Background: Z3 version

[FACT] Every result in these notes used Z3 5.1.0. It was the newest
release when the notes started (2026-10-02). Z3 5.3.0 came out 2026-10-14,
and five more releases followed. Since then Z3 has fixed many soundness
bugs in arrays and lambdas, e.g. `#11267`/`#11322` (stores over lambdas,
which names 5.1.0) and `#11352` (small finite domains).

## The lambda formula (fuzz formula 207, cut down)

[OBS 2026-11-26] Formula 207 of the 2026-11-12 entry (lambdas and binders),
cut down by hand to 15 lines (`lambda_eq.smt2`, full text in the issue):
- the two sides: `f = λx. ite(p1, C[x], L[x])` and `g = ite(p1, C, L)`;
- `C = const(x3b)` and `L = λx. ite(x = x2b, x3a, A[x])`, over 2-bit
  indices and 3-bit values;
- the assertion: `(not (= (= f C) (= g C)))`.

The right answer is `unsat`: split on `p1`, and use extensionality. The
index-by-index expansion is `unsat` in Z3.

The default solver is wrong in every version:

| Z3 | answer | seeds |
|---|---|---|
| 5.1.0 | `sat` | 8 of 8 |
| 5.4.1 | `sat` | 8 of 8 |
| 5.4.2 nightly | `sat` | 4 of 4 |

In all of them:
- `get-value` gives `(= f C)` true, `(= g C)` true, and the assertion
  false;
- `model_validate=true` is silent (checked in 5.1.0 and 5.4.1);
- `sat.smt=true` answers `unsat` (checked in 5.1.0 and 5.4.1).

Each of these changes makes 5.1.0 answer right: a fixed `p1`; `L`
replaced by `A`; a literal default for `C`; reading one index instead of
comparing whole arrays. The full query (`lambda207.smt2`) is also `sat`
in all three versions.

## The narrow-array model (2026-11-19 entry)

[OBS 2026-11-26] `q = (all7 = c7)` over 2-bit indices:
- Z3 5.1.0 gives `q = false` in 6 of the 7 settings tried;
- Z3 5.4.1 and 5.4.2 give `q = true`, which is right;
- Bitwuzla 0.9.1 still gives `q = false`, and `--check-model` reports
  `model check failed`.

Our reading:
- the lambda bug is a live Z3 bug, so it is worth reporting;
- the array-model bug was fixed upstream between 5.1.0 and 5.4.1;
- our 5.1.0 still has both. The formula check already treats Z3's `sat`
  with lambdas as `UNDECIDED`, so neither can make it pass a wrong
  encoding.

## Not checked

- Whether `smt-z3` in lambda mode ever answers wrongly because of this
  bug (none seen).
- Whether upgrading our Z3 changes any recorded number (needs a rebuild
  and `verify_all`).
