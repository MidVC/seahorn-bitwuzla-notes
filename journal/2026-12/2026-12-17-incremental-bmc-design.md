# Incremental BMC · original design and store correction

[OBS 2026-12-17] Historical evidence for step 3.8. See `2026-12-17-step-3.8-incremental-bmc.md`
for the final implementation and `2026-12-18-phase-3-verification.md`
for the combined results. Earlier plans and worktree results below
refer to their original revisions.

Plan step 3.8: instead of one query per bound, unroll k → k+1 by adding only
the new copy of the loop, and check each bound under an assumption literal.
Built in a fifth worktree, `~/builds/seahorn/wt-3.8` (build tree
`build-wt8`): a copy of wt-3.6 (the 3.6 code) with the 3.5 review fixes
applied (`results/step-3.5-2026-12-17/fixes.diff`), plus this step. It runs
while the 3.3 `verify_all` runs and the 3.6 reviewer still uses build-wt6.

## How SeaHorn's mono BMC sees a loop today

[FACT] (SeaHorn `dev18` plus branch bitwuzla-support, read 2026-12-17)
- **`sea bpf` removes every loop before BMC.** It runs
  `fe | unroll | cut-loops | opt | horn --solve`
  (`py/sea/commands.py:1794-1796`). `unroll` copies the loop body
  (`-sea-loop-unroll -unroll-count=B`, :1170-1173), and `cut-loops` cuts
  the back edges that remain (`--horn-cut-loops`, :889). BMC then checks one
  loop-free function.
- **The property is "the exit block is reached".** The mixed-semantics step
  (`--horn-mixed-sem --ms-reduce-main`) leaves `main` with one exit that is
  reached only through `seahorn.fail` (seen in the bitcode of
  `--log=bmc.dumpf`).
- **The engine already encodes any cut-point trace.**
  `SolverBmcEngine::encode` walks `m_cps` and calls
  `VCGen::genVcForCpEdge` for each consecutive pair
  (`lib/seahorn/SolverBmc.cc:425-440` in wt-3.6), threading one symbolic
  store through the edges. So E, H, H, …, H, X (entry, loop head H, exit)
  is an unrolling of the loop at the cut-point level.
- [SUPERSEDED → "Correction: copies of the store do not reuse names" below]
  **Fresh names come from the store.** `SymStore::havoc` names a new value
  after the variant number of the register's current value
  (`lib/seahorn/SymStore.cc:46-104`). Two edges encoded from copies of the
  same store therefore reuse names.
- **Module-level state lives outside the store.** On `main`'s entry block,
  opsem allocates and initializes the globals in its memory manager
  (`lib/seahorn/BvOpSem2.cc:2759-2812`). A forked context shares that
  manager with its parent (`m_memManager(nullptr), m_parent(&o)`,
  :2927-2939).
- **`engine.reset()` does not allow a second `encode()`.** `reset` keeps
  `m_semCtx`, and `encode` returns at once when it is set
  (`SolverBmc.cc:405-410, 443-455`).

[OBS 2026-12-17] What `sea bpf --bound=k` means depends on how `-O3`
reshaped the loop (wt-3.6 build, smt-bw):
- A loop whose error needs 2 body runs (checked after the loop): `unsat` at
  bound 1, `sat` from bound 2.
- A loop with the assertion inside, failing on the 3rd body run: `sat` from
  bound 2.
- A loop with two `break`s whose error needs 3 updates: `sat` from bound 3.

So `--bound` is not "at most k body runs" in general, and it is not used as
the reference below.

[OBS 2026-12-17] **Upstream BMC on a function that still has a loop
answers as if the loop were never entered.** When the cut-point graph has
an entry-to-exit edge, `BmcPass` encodes only that edge; the paths through
the loop head are not in the formula, and nothing is printed. On a loop
(`while (nd()) x += d; sassert(x != 3)`, without unroll and cut-loops) it
answered `unsat`; the error needs 2 iterations. `sea bpf` never reaches
this case, because it cuts the loops first. Upstream issue candidate, not
filed yet.

## Design

- **`seahorn --horn-bmc-inc-bound=K`** (0, the default: off). Mono BMC with
  `--horn-bmc-solver=smt-bw` or `smt-z3`, on a function whose cut points
  are the entry E, the exit X and one loop head H.
- **`sea bpf-inc`**: `fe | horn --solve`, i.e. `bpf` without `unroll` and
  `cut-loops`, so the loop reaches BMC. The bound is passed with
  `--horn-bmc-inc-bound=K`.
- **Bound i** = executions that visit the loop head i times. Bound 0 is the
  edge E→X; bound i ≥ 1 is E→H, (H→H)^(i−1), H→X.
- **Bound 0** is checked in a fresh engine (the trace E, X), as upstream
  does today. This keeps the entry block, where the globals are set up,
  out of the incremental chain: it is encoded once there, in E→H.
- **The chain**, in one solver: add E→H for good. Then, for i = 1..K:
  1. copy the store at H;
  2. encode H→X; its constraints go to the solver as `a_i → c` with a new
     Boolean `a_i`; restore the store and drop those constraints from the
     side list;
  3. check under the assumption `a_i`. `sat`: a failure at bound i.
     `unknown`: the answer is `unknown`. `unsat`: assert `¬a_i`;
  4. encode H→H from the restored store and add it for good; check with no
     assumption. `unsat`: H cannot be visited i+1 times, so no bound can
     fail: stop with `unsat`, complete.
  Names that H→X and H→H share are harmless: the only constraints that use
  the H→X copies sit under `a_i`, which is false from then on.
  [SUPERSEDED → "Correction: copies of the store do not reuse names"
  below: they share no names.]
- **A `sat` is confirmed** by a fresh engine on the trace E, H×i, X. Its
  answer is printed, with its trace and `--cex` harness, by the code that
  prints the normal answer. If it is not `sat`, SeaHorn prints an error and
  answers `unknown`.
- **`unsat`** after bound K means no failure within K visits of H, as
  `sea bpf --bound` does for its bound. stderr says which: "within K visits"
  or "for every bound".
- **Refused, answer `unknown` with a warning:** more than one loop head,
  the direct z3 engine, path BMC, and opsem's vacuity checks (they keep
  their own solver, which would see the H→X constraints). Not a loop
  function (no loop head): one normal check.
- **Not done with incremental BMC, with a warning, answer unchanged:**
  `--log=bmc_core`, `--log=bmc_itp`, the bit-blasted files. They need one
  formula, and an incremental `unsat` has none.
- **Time limit**: per check.
- **`--horn-bmc-inc-check=FILE`**: for each bound, also check that bound
  from scratch in a fresh engine and append
  `INC <i> <incremental> <restarted> <ms> <ms>` (`INC-DIFF` when the two
  answers differ), then `INC-END <answer> <bound> complete|bounded`. This
  is the validation, and the timing for the comparison with restarting
  (plan 4.2).
- **Plain BMC on a function with a loop** (option off) also gets a warning
  that the loop's paths are not checked. Output only; the answer stays
  upstream's.

### Correction: copies of the store do not reuse names (2026-12-17)

[FACT] (SeaHorn `dev18`, read while writing the code) `SymStore::havoc`
asks the store's parent for the new value when there is one
(`lib/seahorn/SymStore.cc:53-54`: `val = m_Parent->havoc(key)`), and the
parent keeps the latest variant of every register. The engine's store has
a parent of its own (`SymStore(ExprFactory&)` makes one,
`include/seahorn/SymStore.hh:78-86`), and a copy shares it (the copy
constructor copies `m_ownedParent`, a `shared_ptr`). So after H→X is
encoded from a copy and the store is restored, H→H still gets names H→X
never used: the two edges share no fresh names. The design is unchanged;
the argument for it no longer needs the literal.

Why I was misled: I read `havoc`'s `else` branch (no parent), which names
the value after the current one, and missed that the engine's store always
takes the first branch.

### Change to the design, before the code: push/pop by default

[FACT] (Bitwuzla 0.9.1 source, adapter in wt-3.8) The adapter's
`check_with_assumptions` turns on unsat assumptions
(`BitwuzlaSolverImpl.cc`, `enableCores()`); Bitwuzla then forces unsat
cores on (`option.cpp:829-834`), and with cores on, variable substitution
is skipped (`variable_substitution.cpp:631-635`). So with assumption
literals, every check of an incremental run would lose that preprocessing,
which 3.3 found can make a check far slower.

So the exits are checked in one of two ways, chosen by
`--horn-bmc-inc-mode`:
- `push` (default): `push()`, add H→X's constraints, `check()`, `pop()`.
- `assume`: the plan's wording, as described above (`a_i → c`, a check
  under `a_i`, then `¬a_i`).

[SUPERSEDED → 2026-12-17-step-3.8-incremental-bmc.md] The stated I3 mode was the initial plan.
Everything else is the same. I2 tests both patterns; I3 runs the default;
I4 runs its cases in both modes.
