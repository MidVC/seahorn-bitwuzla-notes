# Combined verification of SeaHorn with Bitwuzla through 3.8

[OBS 2026-12-18] **VERIFY ALL passed** at 13:32 on `fb62b03e`.
`verify-2026-12-18-1038-fb62b03e/summary.md` records 26 PASS rows,
one coverage INFO row and zero failures. No guard kills. This is a
local result for the revised procedure. The two existing opsem failures
remain visible below.

[OBS 2026-12-17] Scope agreed for this revision. Use the original
functional criteria, fresh reviews, differential tests, generated programs,
replay, coverage and sanitizers. Add an independent finite-state check.
Do not inject faults into the sources. Step 3.7 is still a survey. The
older C8, Q8 and I6 scores measure their respective earlier trees. The
original C11, Q11 and I9 commands including mutation were not run on this
revision. This supersedes expectations of a combined mutation run in
the individual journals.

[OBS 2026-12-18] Tested `bitwuzla-support` at `fb62b03e` with Bitwuzla
0.9.1, Z3 5.1.0 and LLVM 18.1.8 on macOS 26.5.2. The default build has
Bitwuzla enabled, Clam disabled and no Yices. AIGER checks use the
AIGER-enabled library. All paths below are relative to
`$SEAHORN_BUILDS/results` (normally `~/builds/seahorn/results`).
The checkers' negative controls change local copies of logged outputs.
The numerical results in the correctness cases refer to
`verify-2026-12-17-2317-fb62b03e` unless otherwise stated.

## Initial results and corrections

[OBS 2026-12-18] The first run ended with **two failed rows** and
skipped the optional rows. The guard recorded zero kills. The 75 tests
made 110,960 assertions. Read the doctest footer in `units.log` because
the old summary matched “cores of assertions” in fuzzer output. The
summary now matches the doctest line.

- [OBS 2026-12-18] `options` expected six interpolation settings to fail.
  Those became valid in 3.4. The adapter policy and unit cases agree
  (`seahorn/lib/seahorn/Smt/BitwuzlaSolverImpl.cc:89–111` and
  `seahorn/units/units_bitwuzla.cpp:7120–7128`). Corrected the six
  expectations in `scratch/options/settings.txt`. The adapter still
  owns `produce-interpolants` and refuses `interpolants-print-stats`.
- [OBS 2026-12-18] `inc` had one failure. The hard Z3 case correctly
  returned unknown, but measured 418,348 ms for a two-second check.
  The restart took 2,023 ms. The separate hand run had 2,006 ms for
  both. We kept the 1.9–4 s acceptance interval and used `caffeinate -i`
  to prevent idle sleep during the rerun. The first run's wall times
  are unsuitable for a performance claim.
- [OBS 2026-12-18] `verify-2026-12-18-1037-fb62b03e` stopped at the
  build's unit smoke test. Configuration C finished all 88 short checks
  in 50 scripts before their limits (three expired in the prior run).
  The test requires at least one expiration. The next run used the full
  300 scripts per configuration for the build as well, preserving that
  requirement.

[OBS 2026-12-18] For the unchanged-default criteria, sorting and comparing
both `lit/answers-*-smt-bw.txt` files with
`verify-2026-12-16-2033-95567415+7-changed-files` yielded identical
records. Default lit had 127 passes, one expected failure and two
failures in opsem, plus 50 passes in opsem2. The per-command comparison
found 296 agreements with Z3, two Bitwuzla unknowns, two without an
answer from either and zero conflicting answers. All 3,138 formula
translations agreed. Aggregate counts changed intentionally as examples,
unit cases and checks were added. The 22/22 trace replays include the
former lambda-mode limitation.

## Reproduction

[FACT] Run from the URA directory on the configured Mac. The guard
matches the main, Clam, coverage and UBSan build paths. The independent
bound checker is part of the incremental row. See
`scratch/verify_all.sh:256–264,508–519,617–625` in the local workspace.
The script needs the build dependencies and local benchmark inputs.
The published notes alone do not include the verification scripts.
[SUPERSEDED 2026-12-21 → `scratch/README.md`] They are now in `scratch/`.

```sh
CMAKE_BUILD_PARALLEL_LEVEL=3 LIT_JOBS=4 JOBS=3 \
  BITWUZLA_FUZZ_OPT_N=300 PYTHONDONTWRITEBYTECODE=1 \
  caffeinate -i nice bash scratch/verify_all.sh --clam --coverage --sanitizers
```

## Combined rerun on fb62b03e

[OBS 2026-12-18] In `verify-2026-12-18-1038-fb62b03e` all 75 units
passed with 110,964 assertions. The 300-script configuration sweep
exercised timeouts. Default script counts vary slightly as deadlines
expire. This run checked 482 assertion cores and 1,480 expanded script
models. The 1,327 formula models, 5,357 incremental bad-state checks
and 4,621 prefix checks were unchanged. The option row passed 57/57
settings and rejected 15/15 invalid control logs.

[OBS 2026-12-18] The sorted answers and exit codes again matched the 3.3
run. `calloc.01.ll#1` and `calloc.02.ll#1` were the two Bitwuzla unknowns.
Neither solver answered the two `nham.1.ll` commands. The three optional
report rows passed, including their negative controls (36, 36 and 75).
The slow core's printed block again matched the diagnostic replay.
The step journals give the scope of each check.

| Step | Result from this run |
|---|---|
| [3.3](2026-12-16-step-3.3-assertion-cores.md) | 171 cores, 170 confirmed in 60 s and one confirmed separately. Generation took 1,504 ms |
| [3.4](2026-12-16-step-3.4-interpolants.md) | 167 confirmed sequences, four documented refusals. Generation took 2,196 ms |
| [3.5](2026-12-17-step-3.5-cnf-aiger.md) | 197 CNF and AIGER pairs checked, 101 documented refusals. Writing checks took 2,227 ms |
| [3.6](2026-12-17-step-3.6-quantified-bv.md) | 22/22 counterexample replays and seven extra checks passed |
| [3.8](2026-12-17-step-3.8-incremental-bmc.md) | 96 hand runs, 38/38 invalid logs detected, all 1,072 enumerated bounds matched, 200/200 native replays |

[OBS 2026-12-18] I4 passed. The two-second cases returned unknown in
2,000 ms (Bitwuzla) and 2,013 ms (Z3). All four exact-K combinations
reported unsat complete at 3 and identified visit 4 as impossible.
The 137 nonzero hand bounds totaled 4,034 ms incrementally and 4,138 ms
restarted. The 571 nonzero random bounds totaled **157,433 ms
incrementally and 135,384 ms restarted**. This sample shows no overall
speedup. Timings are sums across both solvers, including timeouts.

[OBS 2026-12-18] I3 passed. Native execution found no incorrect decided
verdict. For the 136 inputs that reached the solver, plain Bitwuzla
`bpf --bound=16` agreed with all 136 incremental Bitwuzla and 130
decided incremental Z3 answers. Six incremental Z3 runs were unknown,
including one at bound 0. Fourteen inputs were discharged early. Of the
571 nonzero per-bound comparisons, 126 were sat on both sides, 439 unsat
on both sides, four unknown on both, and two inconclusive on one side
(`p0011` restart timeout, `p0124` incremental timeout). There were no
sat/unsat contradictions.

[OBS 2026-12-18] The 300-program row reproduced 270 Bitwuzla decisions,
29 front-end discharges, one unknown, 3,719 matching formula checks
and 173 successful native replays. Clam without Bitwuzla passed all
eight selector checks. The earlier vacuity row skipped U6 because the
Clam build was stale. After the rebuild, the Clam row ran U6 and
correctly rejected `smt-bw` with exit code 1 and no vacuity report
(`vacuity/hand/clam.log`, `scratch/verify_all.sh:590–611`).

[OBS 2026-12-18] UBSan completed 75/75 tests, opsem, opsem2 and
200 random programs with zero reports. Its separate positive control
produced one report. Guard Malloc passed 75/75 tests with the unit
defaults of 300 random inputs and 50 scripts per option configuration.
The 300-script option sweep used for the regular build is now also
the verification driver's default. The larger 2,000-input run still
uses its own settings.

[OBS 2026-12-18] Coverage was 94.85% across the seven backend files.
See `2026-12-18-phase-3-coverage.md` for the denominator, compiler
warnings, all missed line groups, and ten extra regression probes.

## Interpreting the timing comparison

[OBS 2026-12-18] Recounted the nonzero `INC` records from
`verify-2026-12-18-1038-fb62b03e/inc/loops/runs/*.check`. The time columns
are sums in milliseconds for the same bound on the same input. The
last two rows partition the Z3 total according to whether both checks
finished with a decisive answer.

| Checks | Bounds | Incremental ms | Restart ms |
|---|---:|---:|---:|
| Bitwuzla, all decided | 300 | 13,167 | 5,401 |
| Z3, all | 271 | 144,266 | 129,983 |
| Z3, both decided | 265 | 27,030 | 29,829 |
| Z3, either side unknown | 6 | 117,236 | 100,154 |

To reproduce the groups from the saved logs, run the following in a shell.

```sh
(
cd "${SEAHORN_BUILDS:-$HOME/builds/seahorn}/results/verify-2026-12-18-1038-fb62b03e/inc/loops/runs" || exit 1
for solver in smt-bw smt-z3; do
  awk -v s="$solver" '$1=="INC" && $2>0 {
    g=($3=="unknown" || $4=="unknown") ? "inconclusive" : "decided"
    n[g]++; i[g]+=$5; r[g]+=$6
  } END {for (g in n) print s,g,n[g],i[g],r[g]}' *."$solver".check
done
)
```

[OBS 2026-12-18] The 565 pairs decided by both sides took 40,197 ms
incrementally and 35,230 ms restarted. Six inconclusive pairs accounted
for 17,082 ms of the full 22,049 ms difference. The six **programs**
where Z3 returned unknown form a different set. One stopped at bound
zero, which the timing sums omit. On `p0011` only the restart timed out,
so its final incremental answer was decisive. The data do not establish
a speedup or a ranking between push/pop and assumptions.

[FACT] The engine times prefix and exit work before the callback. The
callback separately times a fresh engine. A final sat confirmation and
the extra K+1 reachability probe are outside the ordinary bound rows.
An end-to-end comparison needs separate elapsed times, the same inputs
in each mode and an explicit treatment of timeouts.
See `seahorn/lib/seahorn/SolverBmc.cc:471–530` and
`seahorn/lib/seahorn/BmcPass.cc:748–801` (branch `bitwuzla-support`,
`fb62b03e`), and `scratch/random_loops.py:125–130,175–180,290–294`.

## Z3 retry after a timeout

[FACT] On `bitwuzla-support` the test change in `0e1c21af` keeps the
answer check after an unscoped timeout. It skips the immediate retry's
model assertion only for Z3 5.1.0 and still checks both models after
pop. See `seahorn/units/units_bitwuzla.cpp:5625–5676` at `fb62b03e`.

[OBS 2026-12-18] Each of three targeted executions passed 52 assertions
(`step-3.8-2026-12-17/repair/timeout-{1,2,3}.log`). This is a local
test workaround. The underlying Z3 question remains in
`loose-ends/parked.md` under “Z3 5.1.0”. The results here are local.
