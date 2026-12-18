# Why the lambda-model guard no longer needs a solver counter

[SUPERSEDED → 2026-12-17-step-3.6-quantified-bv.md] This proposal from
`loose-ends/parked.md` assigned the code in `ensure_model` to the
`get_value` path. Following the caller shows that Bitwuzla 0.9.1
does this work before `check_sat` returns sat. The original text
below records why the counter looked necessary.

**Original entry, parked 2026-11-12**
**Context:** Since plan 1.7, while an assertion has a quantifier the model
gives no values at all. Reading a value can make Bitwuzla 0.9.1 solve again
when a quantifier is outside the assertions (`solver_engine.cpp:236-264`),
so values might come from two models. In lambda mode with the default PHI
encoding, every memory PHI is a pointwise forall. Such a program gets no
counterexample values, and its harness does not reach the error
(`memphi_lambda.c`; criterion E2 of 1.7 fails there). The answer is not
affected.

A precise alternative: every `solve()` raises the statistic
`solver::bv::num_checks` (`bv_solver.cpp:109`, `solver_engine.cpp:60-90`).
Read it after the check and around each `get_value`. If it changed, refuse
that value and every later one of this model (bump the generation). Values
read before are from one model. It depends on Bitwuzla's internal
statistic name, so it should fall back to the current guard if the name is
missing.
**Why parked:** it trades the simple guard for one that depends on
Bitwuzla's internals; the user decides.
**To resume:**
1. Implement the check in `eval_in_model`, with the fallback.
2. Test that a probe17b-style definition refuses later values.
3. Run `memphi_lambda.c` through `check_traces.py`, and remove its
   `// Known: no smt-bw counterexample values` line (the script reports a
   marker that is out of date as a failure).
4. Write mutants for the new lines.

**Effort estimate:** ~half-day with the verification rules
**References:** journal/2026-11/2026-11-12-step-1.7-lambdas-and-binders.md
