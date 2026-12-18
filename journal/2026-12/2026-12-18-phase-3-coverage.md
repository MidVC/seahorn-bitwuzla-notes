# Phase 3 coverage and remaining paths

[OBS 2026-12-18] Source run `verify-2026-12-18-1038-fb62b03e` under
`$SEAHORN_BUILDS/results`. See `2026-12-18-phase-3-verification.md` for
versions, build options, reproduction and the overall verdict.

[OBS 2026-12-18] The coverage row is **INFO**. LLVM reported 2,782/2,933
lines (94.85%) and 133/133 functions across the seven files in
`coverage/report.txt`. The separate changed-line report adds 139 misses
in shared files to the 151 above. Of these 290, 187 intersect added
lines from `git diff -U0 95567415 fb62b03e`. This is C++ instrumentation.
The Python driver is exercised through its commands. The exact lines
and statements are in `coverage/uncovered.txt`.

[OBS 2026-12-18] LLVM warned about 2,700 mismatched function records.
`llvm-cov report -dump` showed hash zero for each. Of 2,413 distinct
names, three also appeared in the selected LCOV functions. All three
were inline methods in `SolverBmc.hh` with positive counts
(`itpIncrements` 166, `setTimeout` 6, `efac` 371). Treat the reported
percentage as an instrumented estimate.

[OBS 2026-12-18] Ten additional cases in
`step-3.8-2026-12-17/repair/edge-cases/` passed on the coverage build.
They exercise 27 lines missed above. Merging only the ten profiles
matching the `seahorn` executable's module signature removed the
cross-binary warning for this check. The separate probe results leave
the original percentage and file unchanged. Both backends returned
unknown on a timeout at bound zero. Unwritable check logs preserved
the solver answer. No invalid harness or Path BMC CNF was created.

[OBS 2026-12-18] The following groups account for all 290 original
misses, including older lines. Paths are relative to `seahorn/` on
`bitwuzla-support` at `fb62b03e`. “Extra” indicates execution in the
separate probes. Ranges include only the missed instrumented lines.

### lib/seahorn/Smt

- `MarshalBitwuzla.cc` 113–116, 229–241, 337–338, 394–395, 511–512.
  Fallback switch arms, free variables, unsupported function declarations
  and a library rejection after validation did not arise on these terms.
  738–748, 779–783, 877, 885, 898, 901–903, 912, 978–980, 997–999.
  The decoder received terms with valid arities, bit-vector array indices
  and positive repeats. No unrecognized leaf or library exception arose.
- `BitwuzlaSolverImpl.cc` 166–167, 199, 213, 228, 237–239, 337.
  No permitted string setting, multiline option, divergent translation,
  constructor error or failed option replay. Lines 464–500 run in a
  child that calls `_exit` without flushing profiles. Lines 516, 526 need
  interrupted system calls. Lines 625, 683–686, 760–769, 802–812,
  892, 940–942, 979–983, 1004–1008 cover an unexpected result code,
  rebuild or scope failures, missing or foreign core members, unsat
  with no assertions, or incorrect interpolant counts. None were seen.
  Lines 1151–1158 handle unapplied lambdas or exceptions on export.
- `BitwuzlaEncodingCheck.cc` 170, 262–263. No bare leaf reached the
  let-printer fallback and the library did not throw in that checker.
  `EncodingCheck.cc` 38, 127, 163, 177, 180, 210, 215, 220, 267, 285,
  299–301. No unknown verdict code, failed Z3 conversion, declaration,
  query construction or unconfirmed difference on these inputs.

### lib/seahorn/BitblastFiles.cc

[OBS 2026-12-18] Lines 33, 35, 74, 76 handle failed reads or missing
headers. Lines 131, 139, 142, 156, 173, 184, 191, 203, 212, 225 cover
invalid deltas, inaccessible or empty files, header bounds, malformed or
missing gate records and undefined outputs. Lines 236, 249 cover failed
writes of the translated CNF. The emitted files and temporary paths did
not exercise these cases.

### lib/seahorn/BmcPass.cc

- 348–352, 621, 651, 656, 742. The instrumented cases reached BMC
  with a return, distinct entry and return, no constant conditional
  branch, no indirect or non-inlined call and a self-edge for each
  accepted loop. Line 523 duplicates a call check performed earlier.
  Lines 674–677 need an unreachable terminator at a destination selected
  as a return by this pass.
- 389–390, 424–425, 481–483, 500–501. The separate timeout suite tests
  warnings for direct and Path BMC. Yices was absent and both generic
  backends accept time limits.
- 771–773, 781–784, 792–798. No opposite decisive answers or failed
  fresh sat confirmation occurred. An inconclusive per-bound comparison
  alone is insufficient to reach these paths.
- 1059–1060, 1090–1091. All printed blocks had names and all returned
  sequences passed the independent check. Lines 1099–1103, 1157–1159,
  1163, 1236, 1252, 1263–1264 need a retained export after unknown, a
  bad or undecided DIMACS comparison or a named abstraction export.
  Lines 1298–1300 use the alternative `--horn-bmc-cexgen` writer.
- **Extra** 423, 551–553, 733–735, 1009, 1014–1016, 1071, 1076–1078,
  1136–1138, 1223, 1306–1308, 1365–1369. Path BMC with a CNF request,
  absent or unwritable logs, bound-zero timeouts and unsupported harness
  suffixes.

### lib/seahorn/SolverBmc.cc and tools/seahorn/seahorn.cpp

- `SolverBmc.cc` 59, 118. Conditional compilation and the smaller
  main-solver limit, exercised separately in the core hand suite.
  Lines 131, 137–138, 144, 147, 153, 155, 374, 376, 384, 390–391, 404
  require a request in the wrong state, an empty or invalid core,
  unsupported confirmation solver, bad partition, failed confirmation
  or contradictory recheck. The driver requests reports after unsat
  and all returned artifacts passed.
- 466, 485–487, 506–508. The driver checks chain preconditions and
  refuses known causes of constraint loss before encoding. The defensive
  length checks never fired. Lines 549–551 reset an engine that the
  tested routes replace or destroy.
- 591–604, 618–619. Renames used one filesystem, and no AIGER-only
  destination failure followed a successful CNF move. Lines 654–656,
  696–698, 703–705, 718–719 cover failure to configure output or
  malformed solver files at engine level. The unit suite separately
  checks truncated files at reader level.
- `tools/seahorn/seahorn.cpp` 75–77. The original coverage workload did
  not request `--version`. The version was checked by the main build and
  separately when identifying the coverage module.
