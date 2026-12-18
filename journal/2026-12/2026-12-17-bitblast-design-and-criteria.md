# CNF and AIGER · original design and criteria C1–C12

[OBS 2026-12-17] Historical evidence for step 3.5. See `2026-12-17-step-3.5-cnf-aiger.md`
for the final implementation and `2026-12-18-phase-3-verification.md`
for the combined results. Earlier plans and worktree results below
refer to their original revisions.

Plan step 3.5: `WRITE_CNF` and `WRITE_AIGER` dump the bit-blasted problem;
uses: race external SAT solvers, run ABC on the AIG, contribute benchmarks.
Written while the 3.3 `verify_all` ran and the 3.4 planted bugs ran on a
worktree build; built in a third worktree (`~/builds/seahorn/wt-3.5`, the
3.4 code plus this step).

## What is there today

- [FACT] Bitwuzla 0.9.1 options `write-cnf` and `write-aiger` ("write bv
  abstraction as CNF/AIGER to filename", `src/option/option.cpp:269-278`).
  The bit-blasting solver adds every assertion it registers (assertions,
  assumptions and lemmas) as an output of its AIG printer, and writes the
  files at the start of each `solve()`, before the SAT call
  (`src/solver/bv/bv_bitblast_solver.cpp:137-138, 188-198, 209-235`). The
  CNF is DIMACS: every output encoded as true, variables renumbered from 1
  (`src/lib/bitblast/aig/aig_printer.cpp:150-226`). The AIGER file has one
  output per registered assertion (the formula is their conjunction); its
  format follows the file name's extension (aiger library).
- [FACT] So the file is the bit-vector abstraction of the last internal
  `solve()`: a check that needs lemmas (arrays, functions, quantifiers, the
  abstraction module for wide `*`, `/`, `%`) rewrites it each round. The
  printer's outputs are never popped, so after a `pop()` the file still
  holds popped assertions.
- [FACT] The installed Bitwuzla was built without AIGER (meson option
  `aiger` false in `build/meson-info/intro-buildoptions.json`); its
  `write_aiger` only prints "Bitwuzla not compiled with AIGER support" to
  stderr (`aig_printer.cpp:137-146`). The aiger library is a meson wrap
  (`subprojects/aiger.wrap`: arminbiere/aiger rel-1.9.19, hash-pinned).
- [FACT] `abstraction` is on by default for widths of 33 bits and more
  (`option.cpp:355-364`).
- [FACT] The adapter refuses both options in `--horn-bw-opt` ("it writes
  files", `BitwuzlaSolverImpl.cc:104-106`). No SAT solver binary is
  installed; `z3 -dimacs` reads DIMACS.
- [OBS 2026-12-17] `bitwuzla --write-cnf` on small SMT-LIB files: a sat
  8-bit factoring gives a CNF Z3 finds satisfiable; `x = x + 1` (decided by
  preprocessing) writes no file; a 64-bit factoring gives a CNF with
  abstraction on (16944 variables) and off (15877); an unsat array formula
  gives a 9-variable CNF that Z3 finds unsatisfiable.
- [OBS 2026-12-17] Feasibility on SeaHorn's formulas: the 70 `smt-bw`
  formulas dumped for the 3.4 probe (opsem tests expected unsat), with
  `--abstraction=false --write-cnf`: 25 CNFs, each with Z3's answer equal
  to Bitwuzla's (24 unsat, 1 sat); 44 decided while preprocessing (no
  file); `calloc.02` answers unknown (constant-array equality) and still
  writes a CNF, which is satisfiable. That CNF says nothing about the
  formula: why the design keeps a CNF of a formula with arrays only when
  Bitwuzla decided it.

## Design

**Options** (SeaHorn, `--horn-bmc-solver=smt-bw` only):
- `--horn-bw-write-cnf=FILE`, `--horn-bw-write-aiger=FILE` (`.aag` ASCII,
  other names binary).
- `--horn-bw-check-bitblast=FILE` (testing): writes the CNF (and the AIGER
  file, if this Bitwuzla has AIGER) to temporary files, has Z3 check them,
  appends one verdict line per kind to FILE, and removes them.

**Who writes.** After the main check and its printed answer, a fresh
Bitwuzla instance (the `--horn-bw-opt` options, `abstraction` off, the
write options) checks the same side condition under the same time limit.
The main solver and its model are untouched; the cost is a second check,
only when asked for. Files go to a temporary directory first and are moved
into place only when kept, so a refused write never leaves or clobbers a
file.

**When a CNF is kept** (else a warning "no CNF: REASON", no file):
- *Exact*: every side condition is Boolean or bit-vector (no array sort,
  no function application, no binder). With abstraction off, the CNF holds
  the whole formula, so it is equisatisfiable with it whatever Bitwuzla's
  answer, including `unknown` at a time limit: the case for racing other
  SAT solvers.
- *Decided*: otherwise (arrays, lambdas, quantifiers), the CNF is the last
  abstraction Bitwuzla solved, which has the formula's answer only when the
  check decided. Kept only if the writing check answered `sat` or `unsat`.
- A writing check whose decided answer differs from the main check's: an
  error, no file.
- No file from Bitwuzla: "Bitwuzla did not bit-blast the formula (it was
  decided while preprocessing, or bv-solver=prop)".
- AIGER asked for, CNF written but no AIGER file: "this Bitwuzla was built
  without AIGER support (meson option aiger)".
- Another solver: "only Bitwuzla bit-blasts (--horn-bmc-solver=smt-bw)".

**Adapter API** (`bitwuzla_solver_impl`, not the generic interface):
`write_bitblasted(cnf, aiger)` before anything is added: sets the write
options and `abstraction=false`, and makes a new instance; false once
something was added. Writing stays out of `--horn-bw-opt`.

**Engine:** a static `SolverBmcEngine::writeBitblasted(side, settings...)`
does the work above (callable from the unit tests), and a member wraps it
with the engine's side condition, answer and time limit. `BmcPass` prints
"bit-blasted: CNF FILE, V variables, C clauses (exact|decided)".

**The check** (`--horn-bw-check-bitblast`): Z3 reads the CNF (its DIMACS
reader) under 60 s. Line per kind: `CNF-OK V C exact|decided ANSWER ms`
when Z3's answer equals the main answer (if the main answer is `unknown`,
Z3's answer on the side condition); `CNF-BAD ...` when it differs;
`CNF-UNKNOWN ...` when Z3 does not decide; `NO-CNF ms REASON`. AIGER: the
file is read back (ASCII or binary), turned into clauses, and checked the
same way: `AIG-OK` / `AIG-BAD` / `AIG-UNKNOWN` / `NO-AIG`.

**AIGER for testing:** a second Bitwuzla 0.9.1, the same configuration plus
`-Daiger=true`, in `~/opt/bitwuzla-0.9.1-aiger`; SeaHorn's binaries run
with it through `DYLD_LIBRARY_PATH`. The installed one stays as is.

## Pass criteria (written before the code)

- **C1, unit tests** (adapter and engine): sat and unsat bit-vector
  formulas give a CNF that Z3 agrees with; a formula decided while
  preprocessing gives no file; an array formula gives a CNF only when
  decided (and its answer); `bv-solver=prop` gives no file;
  `write_bitblasted` after an `add` is refused; with a time limit hit, an
  exact formula keeps its CNF and an array formula does not; without AIGER
  support, the AIGER reason; with it (the second library), the AIGER file
  read back agrees with Z3. Nothing is left in the temporary directory.
- **C2, fuzzer:** random formulas from the existing generator (300): for
  each kept CNF, Z3's answer on it equals Z3's answer on the formula: 0
  different. Counts by reason reported; at least a quarter of the
  formulas without a binder get a CNF.
- **C3, hand runs** (new `scratch/mwe/cnf.c`): `smt-bw` writes the CNF and
  `z3 -dimacs` agrees with the answer; `.aag` and `.aig` with the AIGER
  library, read back and checked; with the installed library, the AIGER
  reason and the CNF still written; `smt-z3` and `z3`: the warning, no
  file; local search alone: no file; an exact formula under a time limit:
  `unknown`, and the CNF written; a default-memory (array) program under a
  time limit: no file; an unwritable path: an error, no crash.
- **C4, safe failure:** as in C3: every refusal is a warning and no file;
  never a CNF whose answer can differ from the formula's.
- **C5, answers unchanged:** opsem and opsem2, `smt-bw` with
  `--horn-bw-check-bitblast`, with the AIGER library, under the memory
  guard: every answer and exit code equals the default `smt-bw` run's; 0
  guard kills.
- **C6, every file checked:** on those runs, each `smt-bw` RUN line has
  exactly one CNF line and one AIGER line; 0 `CNF-BAD`, 0 `AIG-BAD`; every
  `NO-CNF` and `CNF-UNKNOWN` counted, with only the listed reasons. At
  least 20% of opsem's RUN lines get `CNF-OK` (the probe: 25 of 70), and
  every `CNF-OK` has an `AIG-OK`; opsem2 at least one.
- **C7, the default unchanged:** without the new options, every other
  `verify_all` row gives the numbers of the run before.
- **C8, planted bugs** by a separate agent that has not seen the tests
  (`MUTATE_MODE=cnf`): score, every survivor explained.
- **C9, coverage:** every new line run, or listed with a reason.
- **C10, review:** a fresh agent, on the code and this design.
- **C11:** the full `verify_all` (on this step's commit or a later one of
  the 3.4 to 3.8 series): every row PASS, with a `cnf` row for C3 to C6.
- **C12, an example:** `scratch/mwe/cnf.c`, answered by `run_mwe.sh` with
  both solvers.

Not in this step: running ABC or another SAT solver on the files (none is
installed; Z3 checks them); a CNF of the formula before preprocessing;
CNFs of the vacuity checks; switching the installed Bitwuzla to one with
AIGER.
