# Craig interpolants · original design and criteria C1–C12

[OBS 2026-12-16] Original 3.4 design. The implementation and combined
results are in `2026-12-16-step-3.4-interpolants.md` and
`2026-12-18-phase-3-verification.md`.

Plan step 3.4: `PRODUCE_INTERPOLANTS` and `get_interpolant(s)`; check the
build supports them; uses from least to most ambitious (loop-invariant
candidates from sequence interpolants; interpolation-based model checking,
thesis-sized). Written while `verify_all` for 3.3 ran: design and criteria
only, no code until 3.3 is committed.

## What is there today

- [FACT] Bitwuzla 0.9.1 API (`include/bitwuzla/cpp/bitwuzla.h`):
  `get_interpolant(A)` gives I with A → I and I ∧ B unsat, where B is every
  current assertion not in A; `get_interpolants({F1, ..., Fn})` gives a
  sequence for A_i = F1 ∪ ... ∪ Fi, which is inductive:
  I_i ∧ F_{i+1} → I_{i+1} (`src/interpolator.h`). Both need the last check
  unsat, `PRODUCE_INTERPOLANTS` set, and every term in A currently asserted
  (`api/cpp/bitwuzla.cpp:1658-1740`).
- [FACT] `Options::finalize` forces the SAT solver to CaDiCaL and turns
  `abstraction_assert` off when interpolants are on (`option/option.cpp:835-850`);
  with an external SAT solver factory it throws (`bitwuzla.cpp:1409`).
- [FACT] Interpolants come from substitution (A or ¬B once local symbols
  are gone) or from the bit-level proof (`interpolator.cpp:285-330`). The
  bit-level route throws `Unsupported` for lemmas that mix A and B symbols
  or use fresh variables (`solver/bv/bv_interpolator.cpp:249,262,325`), so
  array lemmas can make it refuse. `DBG_CHECK_INTERPOLANT` throws
  "interpolant check failed" instead of returning a wrong one
  (`solving_context.cpp:196-212`).
- [FACT] The adapter refuses every interpolant option in `--horn-bw-opt`
  ("SeaHorn asks Bitwuzla for no interpolants", `BitwuzlaSolverImpl.cc:98-106`).
  There is no Bitwuzla term → Expr converter: `decode_bitwuzla_value`
  (`MarshalBitwuzla.cc:712`) reads values only. Z3 4.8+ has no interpolants.
- [OBS 2026-12-16] The installed binary produces them. On
  y = x+1, 16 < x < 240 | z = y, z < 5 it gives "y[7:4] ≠ 0" and a second
  interpolant over z. Arrays (`store`/`select` across A and B): "mixed
  lemmas not supported". UF and a read-over-write: fine.
- [OBS 2026-12-16] Edge cases (SMT-LIB): A = every assertion gives `false`;
  an Expr in two increments is fine; cores and interpolants together are
  fine; an empty increment is a parse error, so the API's behaviour for one
  is unknown and the adapter must not send one. Local search alone never
  answers unsat (killed at 20 s).
- [OBS 2026-12-16] Feasibility on SeaHorn's own formulas: the `smt-bw`
  formula of each opsem `.ll` test that expects unsat (dumped with `-o`),
  its assertions split in order into 2 and 4 increments. 70 tests: 68
  unsat; 136 queries, 132 gave interpolants, 4 refused ("lemmas that use
  fresh variables", on `load.store.i1.01` and `muchang.gstr`); each 0.2 s and
  under 1 MB. Most are `true`/`false`, as preprocessing already decides
  these tests. Probe: `scratchpad/ip/probe_itp.py`, log `scratchpad/ip/probe.log`.
- [OBS 2026-12-16] A loop example (`scratchpad/ip/range.c`: `x < 10`, up to
  3 rounds of `x += nd() % 4`, `sassert(x < 30)`), one increment per
  assertion: `true` × 4, then "x[31:4] = 0" (x < 16) for five steps, then
  facts about the loop's exit value, then `¬verifier.error`. Bit-level: x < 16
  prints as 28 conjoined bit tests. So interpolants are useful on SeaHorn
  formulas but can be long, and printing needs the 3.3 size guard.

## Design

**Solver interface** (`Solver.hh`), defaults keep every other solver as is:
- `virtual bool enable_interpolants() { return false; }`
- `virtual std::string interpolants(const std::vector<ExprVector> &parts,
  ExprVector &out)`: default "this solver gives no interpolants". Returns ""
  and one interpolant per part on success; otherwise a reason and `out`
  unchanged. Part i is the increment F_{i+1}; every Expr must be one given
  to `add()` in an open scope.

**Bitwuzla adapter:**
- `enable_interpolants()`: sets `PRODUCE_INTERPOLANTS`, then a new instance
  with the assertions in their scopes (as `enableCores()` does; the shared
  part becomes one helper). Ends models and cores. `reset()` turns it off.
- `interpolants()`: refuses (a reason, nothing else) unless interpolants are
  on and the last check in this generation was a plain `check()` that
  answered unsat; refuses an Expr that is not an open assertion. Empty
  increments are never sent: a leading run of them gets `true`, a trailing
  run that leaves B empty gets `false` (both are interpolants: A → true and
  true ∧ B unsat as the check was unsat; A unsat gives A → false, and
  false ∧ ∅ is unsat), and an empty increment in the middle repeats the
  interpolant before it (I ∧ ∅ → I). Bitwuzla gets the rest. Any
  `bitwuzla::Exception` is a reason ("Bitwuzla gives no interpolants: ...").
- **Term → Expr decoder** (`MarshalBitwuzla.cc`): iterative, with a cache, so
  shared subterms are read once. Leaves: Booleans and bit-vector values, and
  constants and function symbols through the reverse of the marshaller's
  cache (only terms SeaHorn itself made). Operators: the inverse of the
  marshaller's table (Boolean, equality, every bit-vector operator, indexed
  ones with their indices, `select`/`store`/const array, function
  application), plus `BV_COMP`, which the interpolator makes, as
  `ite(a = b, #b1, #b0)`. [SUPERSEDED → 2026-12-16-step-3.4-interpolants.md, Built: no function symbols
  or applications; the adapter has no uninterpreted functions, and a
  lambda or its application is refused.] Anything else (a constant SeaHorn did not make, a
  bound variable, a lambda, floating point, a kind not in the table) throws,
  and the adapter gives no interpolants: all or nothing.
- `--horn-bw-opt` accepts `interpolants-algo`, `interpolants-lift`,
  `interpolants-subst`, `interpolants-simp` and `dbg-check-interpolant`
  [SUPERSEDED → 2026-12-16-step-3.4-interpolants.md, F7: its long name is
  `check-interpolant`];
  `produce-interpolants` stays refused (the adapter sets it) and the two
  statistics options too (they print to stdout) [SUPERSEDED → 2026-12-16-step-3.4-interpolants.md, F7: only
  `interpolants-print-stats` prints; `interpolants-stats` only computes
  statistics, and is accepted].

**Engine** (`SolverBmcEngine`, mono BMC with `--horn-bmc-solver=smt-*`):
- `VCGen` records, when asked, the size of the side condition after each
  block it encodes (topological order, including the target's last step).
  Nothing changes for callers that do not ask.
- `interpolants(out, timeout_ms)` after an unsat answer: `enable_interpolants()`,
  a second check with the smaller of `--horn-bmc-itp-timeout` (default 60 s)
  and the solver limit, then one increment per block: the side conditions
  added by that block, each Expr once (in its first block). The last
  increment is B. A sat second check is an error message (one answer is
  wrong); anything but unsat is a reason.
- **Confirmation by a fresh solver** (not in interpolant mode) before
  anything is given: with I_0 = true and I_{n+1} = false, for each i,
  I_i ∧ F_{i+1} ∧ ¬I_{i+1} must be unsat. By induction this gives
  A_i → I_i and I_i ∧ B_i unsat for every i, and each check holds one
  block's conditions and two interpolants, so it is small. Also checked
  without a solver: each I_i uses only constants that occur in both A_i and
  B_i. Any check that fails gives no interpolants, with the reason; a sat
  answer is also an error message.
- `--log=bmc_itp` (`BmcPass`): after the answer is printed and flushed,
  `ITP BEGIN`, one line `after <function>@<block>: <I>` per boundary (the
  3.3 size guard: over 100000 nodes as a tree prints a placeholder), then
  `ITP END`; otherwise `WARN no interpolants: <reason>`. The direct Z3
  engine has none: the same warning.
- Hidden `--horn-bmc-check-itp=FILE` (tests): Z3 rechecks each sequence
  independently, on the full partitions: A_i ∧ ¬I_i unsat, I_i ∧ B_i unsat,
  and the inductive step, 60 s each. One line per run [SUPERSEDED → 2026-12-16-step-3.4-interpolants.md, F9:
  per unsat run of the generic engine; none for the direct Z3 engine or
  another answer, as C6 counts them]: `ITP-OK <n> <ms> ms`,
  `ITP-BAD <i> <what>`, `ITP-UNKNOWN <i> <what>`, or `NO-ITP <ms> ms <reason>`.

**Safe failure:** interpolants are printed only when Bitwuzla gave all of
them, SeaHorn read all of them, and a fresh solver confirmed the whole
sequence; otherwise nothing but the reason. The BMC answer never depends on
them, and it is printed before they are computed.

## Pass criteria (written before the code)

- **C1, unit tests** (`units_bitwuzla`, new test case):
  - `enable_interpolants()` true for Bitwuzla, false for `z3_solver_impl`;
  - on the probe formula as Exprs, parts `{a1, a2}, {b1}`: two interpolants,
    each accepted by Z3 (A_i → I_i, I_i ∧ B_i unsat), I_1 over `y` only,
    I_2 over `z` only;
  - a leading empty part gives `true`, a trailing part that takes every
    assertion gives `false`, a middle empty part repeats the one before;
  - refusals, each with a reason and `out` unchanged: not turned on; before
    any check; after `sat`; after `unknown` (a time limit); after a check
    with assumptions; an Expr that was never asserted; one in a popped
    scope; a mixed array formula (Bitwuzla refuses);
  - with a scope open, the interpolants are right and `pop()` still
    restores the assertions;
  - it ends a model; `reset()` turns it off.
- **C2, fuzzers.**
  - Decoder round trip: random Exprs (the existing generator) encoded and
    decoded back are equivalent for Z3 (0 different), or identical.
  - Interpolant fuzzer: random unsat sets of assertions (bit-vectors, with
    UF and arrays in some), split at random into increments. Every sequence
    given is accepted by Z3 (both conditions and the inductive step) and
    uses only shared constants: 0 bad. Each refusal counted by reason; only
    the listed reasons are allowed (Bitwuzla refuses, a term SeaHorn cannot
    read, unknown). At least half of the bit-vector-only sets get a sequence.
- **C3, SeaHorn hand runs** (new `scratch/mwe/itp.c`, the loop example):
  - `smt-bw --log=bmc_itp`: `unsat`, one `ITP` block with one line per
    boundary, `ITP-OK` in the check file;
  - `smt-z3` and `z3` with `--log=bmc_itp`: `unsat`, the warning, no `ITP`
    block (`NO-ITP` for `smt-z3`);
  - a `sat` program: no `ITP` block, nothing in the check file;
  - without `--log=bmc_itp`: no second check (nothing in the check file);
  - `--horn-bw-opt=interpolants-algo=pudlak`: `ITP-OK`.
- **C4, safe failure** on SeaHorn inputs: a refusal (a `.ll` test where
  Bitwuzla refuses, such as `muchang.gstr`), and a second check that runs
  out of time (`--horn-bmc-itp-timeout=1` on a slow example): the answer,
  no `ITP` block, a `NO-ITP` line with the reason.
- **C5, answers unchanged:** opsem and opsem2, `smt-bw` with
  `--log=bmc_itp --horn-bmc-check-itp`, under the memory guard: every
  answer and exit code equals the default `smt-bw` run's; 0 guard kills.
- **C6, every sequence checked:** on those runs, every unsat RUN line has
  exactly one `ITP-OK` or `NO-ITP` line; 0 `ITP-BAD`; each `ITP-UNKNOWN`
  and `NO-ITP` counted and explained, with only the allowed reasons. At
  least 75% of opsem's unsat RUN lines get `ITP-OK` (the probe: 132 of
  136 queries); opsem2 reported, with at least one. Reported, not judged:
  sequence lengths, sizes, and time.
- **C7, the default unchanged:** without `--log=bmc_itp`, every other
  `verify_all` row gives the numbers of the 3.3 run.
- **C8, planted bugs** by a separate agent that has not seen the tests
  (adapter, decoder, `VCGen` recording, engine, `BmcPass`;
  `MUTATE_MODE=itp`): score, and every survivor explained.
- **C9, coverage:** every new line run, or listed with a reason.
- **C10, review:** a fresh agent, on the code and this design.
- **C11:** `verify_all.sh --clam --coverage --mutation --sanitizers`: every
  row PASS, with a new `itp` row for C3 to C6, and C1/C2 in `units`.
- **C12, an example:** `scratch/mwe/itp.c`; `run_mwe.sh` answers it `unsat`
  with both solvers.

Not in this step: loop invariants from the interpolants (checking that a
candidate is inductive and feeding it back); interpolation-based model
checking (thesis-sized); interpolants with Path BMC (dropped);
interpolants in the Z3 adapter; making bit-level interpolants shorter.
