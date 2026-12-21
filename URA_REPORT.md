# Bitwuzla in SeaHorn

**Fall 2026 undergraduate research assistantship · Hanyang Lu · University of Waterloo · December 21, 2026**

I investigated whether SeaHorn could use Bitwuzla to find and explain assertion failures in C programs, and how that choice affected the problems it solved within a fixed budget. The [SeaHorn PR](https://github.com/seahorn/seahorn/pull/618) contains the implementation, unit tests and CI workflow. This repository contains the research record, benchmark runner and data.

**Already have SeaHorn installed?** Start with the [two C examples](#check-a-program-and-replay-the-bug). To check the main results without installing a solver, run the [Python calculation](#recompute-the-headline-results-from-this-repository) against the published tables.

## Main results

- [FACT] SeaHorn can use Bitwuzla for monolithic bit-vector bounded model checking (BMC) and assertion reachability checks. The new `sea bpf-inc` driver checks a single loop incrementally with either Bitwuzla or Z3. The existing direct Z3 engine remains the default.
- [OBS 2026-12-03] In a fixed set of **843 tasks**, Bitwuzla decided **684** and each Z3 route decided **659** under a 120-second limit. The difference came mainly from AWS C Common. Across the full set of runs, no task received both a definite `sat` and a definite `unsat`. Shared mistakes in the program encoding still affected both solvers.
- [OBS 2026-12-18] We checked **1,072 bounds** against independent state enumeration. All matched. All **200 generated incremental counterexamples** reproduced the error in native execution. The timing experiment showed no overall incremental speedup.
- [OBS 2026-12-21] [PR #618](https://github.com/seahorn/seahorn/pull/618) is open for review against `dev18`. All five [PR checks](https://github.com/seahorn/seahorn/pull/618/checks) passed at `5665f07c`. Floating-point support remains a design study.

### Reading guide

1. [Which revision to use](#which-revision-to-use)
2. [Build and install](#build-and-install)
3. [Check a program and replay the bug](#check-a-program-and-replay-the-bug)
4. [Run the other features](#run-the-other-features)
5. [How the implementation works](#how-the-implementation-works)
6. [Verification methods and evidence](#verification-methods-and-evidence)
7. [Benchmark design and results](#benchmark-design-and-results)
8. [Reproduce the benchmark](#reproduce-the-benchmark)
9. [Upstream contributions and findings](#upstream-contributions-and-findings)
10. [Limits and next experiments](#limits-and-next-experiments)

The [notes key](README.md#markers) distinguishes source facts, dated observations, hypotheses and open questions. A marker introducing a procedure or table applies to that whole block. All SeaHorn source links below use the submitted revision unless the text identifies a historical snapshot.

## Which revision to use

[FACT] The benchmark predates the final features. These are the revisions needed to compare like with like.

| SeaHorn revision | Use it for |
| --- | --- |
| [`839a3d57`](https://github.com/seahorn/seahorn/commit/839a3d574ada12e2eea0a70a6e6dffa3b52c0183) | Original `dev18` baseline. Compare the direct Z3 engine with the generic Z3 adapter. |
| [`95567415`](https://github.com/MidVC/seahorn/commit/95567415f773133a7b7cdf92239a2a668833b2b8) | Published 843-task campaign. Includes solver options, time limits, vacuity checks and the local search budget. |
| [`fb62b03e`](https://github.com/MidVC/seahorn/commit/fb62b03e468a0e9ca18a3ad8c29c34de7107fa87) | Combined verification of assertion cores, interpolation, Boolean export, quantified models and incremental BMC. |
| [`5665f07c`](https://github.com/MidVC/seahorn/commit/5665f07cfa4bb73120c33b8215f97574d7319da3) | Recommended checkout for the examples. Formatting follow-up, local unit and enumeration reruns, and CI. |

[FACT] The three routes answer the same kind of reachability question. Direct `z3` is the existing specialized engine. `smt-z3` and `smt-bw` use the generic [`solver::Solver` interface](https://github.com/MidVC/seahorn/blob/5665f07cfa4bb73120c33b8215f97574d7319da3/include/seahorn/Expr/Smt/Solver.hh). Comparing the generic routes holds more of SeaHorn's plumbing constant. Running direct Z3 as well checks whether introducing the generic route changes the result.

| Result | Interpretation for the error query |
| --- | --- |
| `sat` | The encoded constraints admit a path to the error. Inspect the trace and replay it to check that it corresponds to a program execution. |
| `unsat` | The encoded error path is impossible within the checked bound. A complete result needs a separate reason that later visits cannot occur. |
| `unknown` | The solver or encoder could not decide. A timeout or unsupported expression is not a safety result. |
| No answer | Check the front end, exit code and diagnostics. Some invocations only generate a formula. A crash or a help message is not a verdict. |

## Build and install

[OBS 2026-12-18] The main test environment used Apple Silicon, macOS 26.5.2, LLVM/Clang 18.1.8, C++17, Bitwuzla 0.9.1 with CaDiCaL, and Z3 5.1.0. Clam was off and Yices was absent. A separate Clam build without Bitwuzla tested optional dependencies and rejection of unavailable selectors. The [original build log](journal/2026-10/2026-10-14-bitwuzla-build-and-link.md) records compiler and library versions. The [build configurations](journal/2026-10/2026-10-14-build-configurations.md) explain the libc++ flags.

[FACT] The following recipe targets that macOS layout. Start in an empty working directory in a Bash shell. It assumes Git, CMake, Ninja, Python 3, Meson, pkg-config, GMP, MPFR, Boost, LLVM 18 and Z3 are available. Set the three dependency prefixes to the installations on your machine. Keep the compiler and C++ runtime consistent across the two builds. For the Linux CI environment use the [workflow](https://github.com/MidVC/seahorn/blob/5665f07cfa4bb73120c33b8215f97574d7319da3/.github/workflows/test-seahorn-docker.yml) and [container build script](https://github.com/MidVC/seahorn/blob/5665f07cfa4bb73120c33b8215f97574d7319da3/docker/build_seahorn.sh) as references.

### 1. Build the shared Bitwuzla library

```sh
export WORK="$PWD"
export LLVM=/opt/homebrew/opt/llvm@18
export BOOST=/opt/homebrew/opt/boost
export Z3_PREFIX=/opt/homebrew/opt/z3
export BW="$WORK/bitwuzla-install"
export SRC="$WORK/seahorn"
export BLD="$WORK/build"
export PATH="$LLVM/bin:$Z3_PREFIX/bin:$PATH"

git clone --branch 0.9.1 --depth 1 https://github.com/bitwuzla/bitwuzla.git "$WORK/bitwuzla"
(
  cd "$WORK/bitwuzla"
  CC="$LLVM/bin/clang" CXX="$LLVM/bin/clang++" \
    ./configure.py release --shared --aiger --prefix "$BW"
  ninja -C build -j 4 install
)
```

[FACT] `--aiger` enables the circuit export example. The ordinary backend and DIMACS export work without it. The [finder](https://github.com/MidVC/seahorn/blob/5665f07cfa4bb73120c33b8215f97574d7319da3/cmake/FindBitwuzla.cmake) requires a shared library, matches the headers to its prefix, reads the installed version from package metadata or `bitwuzla::version()`, and compiles a C++ link probe. The minimum requested version is 0.9. The results here apply to 0.9.1.

### 2. Build the submitted SeaHorn branch

```sh
git clone --branch bitwuzla-support https://github.com/MidVC/seahorn.git "$SRC"
git -C "$SRC" checkout --detach 5665f07cfa4bb73120c33b8215f97574d7319da3
cmake -S "$SRC" -B "$BLD" -GNinja \
  -DCMAKE_BUILD_TYPE=RelWithDebInfo \
  -DCMAKE_C_COMPILER="$LLVM/bin/clang" \
  -DCMAKE_CXX_COMPILER="$LLVM/bin/clang++" \
  -DCMAKE_CXX_FLAGS="-nostdinc++ -I$LLVM/include/c++/v1 -D_LIBCPP_ENABLE_CXX17_REMOVED_UNARY_BINARY_FUNCTION" \
  -DBOOST_ROOT="$BOOST" -DLLVM_DIR="$LLVM/lib/cmake/llvm" \
  -DZ3_ROOT="$Z3_PREFIX" -DWITH_CLAM=OFF \
  -DWITH_BITWUZLA=ON -DBITWUZLA_HOME="$BW" \
  -DCMAKE_INSTALL_PREFIX="$BLD/run"

# Run the extra target once in a fresh checkout. It clones companion projects.
cmake --build "$BLD" --target extra
git -C "$SRC/llvm-seahorn" checkout --detach 92258148416984b19111a44b9a2f660f7c4132a6
git -C "$SRC/sea-dsa" checkout --detach 1e33f160e8c0b3f395176af019efd7f67f82a79b
git -C "$SRC/clam" checkout --detach 3eaf0164d6542962f603d156fd7fcc87c7165129
cmake -S "$SRC" -B "$BLD"
cmake --build "$BLD" --parallel 4 --target install units_bitwuzla
export PATH="$BLD/run/bin:$BW/bin:$PATH"
seahorn --version
z3 --version
```

[OBS 2026-12-21] The three companion revisions above came from the project checkout. The `extra` target by itself follows moving `dev18` branches. I checked both CMake configuration passes in a clean local checkout with these dependencies, an installed AIGER-enabled Bitwuzla and a Ninja dry run. I used the existing installations for the executable tests. The local install reported Bitwuzla 0.9.1 and retained a configuration-time SeaHorn stamp of `fb62b03e` after formatting. Record `git -C "$SRC" rev-parse HEAD` alongside the binary version and build logs.

[FACT] [CMake options](https://github.com/MidVC/seahorn/blob/5665f07cfa4bb73120c33b8215f97574d7319da3/CMakeLists.txt#L180-L216) are `AUTO` (default, enable if found), `ON` (require it) and `OFF` (disable it). An explicit `BITWUZLA_HOME` pins the search to that prefix and makes it required unless disabled. Use a fresh build directory when comparing configurations. Install before running the Python driver and tests so that `sea` finds the companion binaries, headers and runtime library.

## Check a program and replay the bug

[OBS 2026-12-21] These examples were exercised on the existing local installations. Run in a fresh directory so that old output files cannot be mistaken for the new run.

```sh
mkdir -p "$WORK/examples"
cd "$WORK/examples"
cat > loop.c <<'C'
#include "seahorn/seahorn.h"
extern int nd_int(void);
int main(void) {
  int x = 0;
  while (nd_int()) {
    x += 3;
    sassert(x != 9);
  }
  return 0;
}
C
cat > safe.c <<'C'
#include "seahorn/seahorn.h"
extern unsigned nd_uint(void);
int main(void) {
  unsigned x = nd_uint();
  assume(x < 100);
  sassert(x + 1 > x);
  return 0;
}
C
```

### Solve, inspect and replay

```sh
sea bpf -m64 --bmc=opsem --bound=8 --horn-bmc-solver=smt-bw \
  --log=cex --cex=bug.ll --horn-bw-check-encoding=encoding.log \
  -o query.smt2 loop.c
sea cex -m64 --run -g -o replay loop.c bug.ll
z3 query.smt2
bitwuzla query.smt2
```

[OBS 2026-12-21] The first command printed `sat`. The harness supplies the nondeterministic inputs. Native replay printed `__VERIFIER_error was executed`. Both standalone solvers returned `sat` on the dump. These checks answer different questions. A solver can agree with the printed formula while the program fails to follow that trace. Replay checks the step back to the program.

[FACT] `--log=cex` prints a trace. `--cex` writes an LLVM harness. `-o` writes SMT-LIB. The testing option `--horn-bw-check-encoding` asks whether the Bitwuzla translation and SeaHorn's Z3 translation of an assertion can differ for any assignment. The [Z3 checker](https://github.com/MidVC/seahorn/blob/5665f07cfa4bb73120c33b8215f97574d7319da3/lib/seahorn/Smt/EncodingCheck.cc) tests their disequality. An unsatisfiable disequality gives `SAME`. A witness gives `DIFFERENT`. Treat `UNDECIDED`, `UNCHECKED` and `NOT-ENCODED` as separate gaps. Diagnostic logs can append across runs. The SMT-LIB file does not capture all effective engine settings.

### Compare solvers

```sh
for solver in z3 smt-z3 smt-bw
do
  sea bpf -m64 --bmc=opsem --bound=8 --horn-bmc-solver="$solver" loop.c
  sea bpf -m64 --bmc=opsem --bound=8 --horn-bmc-solver="$solver" safe.c
done
```

[FACT] Expected answers are `sat` for `loop.c` and `unsat` for `safe.c`. The first loop can continue until `x` reaches 9. In the second program the assumption excludes the maximum unsigned value, so addition by one cannot wrap. Optimization may replace the arithmetic with a comparison. Check the optimized LLVM IR before treating a C example as coverage of a particular encoder operator.

## Run the other features

[FACT] The commands below use the same shell and examples. They target the generic route with `--bmc=opsem`. Use a separate filename for each artifact. Unless stated otherwise, the printed solver verdict is the answer to the original query. A missing diagnostic artifact has its own explanation.

### Incremental checking

```sh
for k in 2 8
do
  sea bpf-inc -m64 --bmc=opsem --horn-bmc-solver=smt-bw \
    --horn-bmc-inc-bound="$k" loop.c
done

sea bpf-inc -m64 --bmc=opsem --horn-bmc-solver=smt-z3 \
  --horn-bmc-inc-bound=8 --horn-bmc-inc-mode=assume \
  --horn-bmc-inc-check=inc.tsv loop.c
cat inc.tsv
```

[OBS 2026-12-21] At two visits the diagnostic was `unsat within 2 visits of the loop head`. At eight it was `sat at bound 3`. The third addition reaches 9. The comparison log for Z3 showed matching `unsat` results at visits 0, 1 and 2 and matching `sat` results at 3. The bound counts visits to the optimized loop head. Optimization can change how these correspond to source iterations.

[FACT] `sea bpf` uses an already bounded program. `sea bpf-inc` preserves the loop and requires a positive `--horn-bmc-inc-bound`. Its default `push` mode checks an exit in a temporary scope. `assume` guards that exit with a fresh literal. `--horn-bmc-inc-check` also solves each visited bound from scratch for comparison. Each `INC` row records the bound, incremental result, restarted result and two times in milliseconds. Inspect `INC-END` for how the search stopped. This comparison mode adds work. Leave it off when measuring the ordinary command.

### Engine selection, options and limits

```sh
sea bpf -m64 --bmc=opsem --bound=8 --horn-bmc-solver=smt-bw \
  --horn-bw-opt=bv-solver=preprop --horn-bmc-solver-timeout=5 \
  --log=bw.opts loop.c

sea bpf -m64 --bmc=opsem --bound=8 --horn-bmc-solver=smt-bw \
  --horn-bw-opt=bv-solver=prop --horn-bw-opt=prop-nprops=10000 \
  --horn-bw-opt=prop-nupdates=2000000 --horn-bmc-solver-timeout=5 loop.c
```

[FACT] Repeat `--horn-bw-opt=NAME=VALUE` for multiple settings. The adapter validates names and values and owns model, core and interpolant production, solver deadlines and output files. `--log=bw.opts` shows effective settings. A valid setting can still be inactive for a particular build or SAT engine.

| Choice | What to expect |
| --- | --- |
| `bv-solver=bitblast` | Reduce the bit-vector problem to Boolean constraints for the SAT solver. |
| `bv-solver=preprop` | Try bounded propagation first and fall back to bit-blasting. The two stages run sequentially. |
| `bv-solver=prop` | Use local search alone. A finite budget can expire without finding a witness. Treat `unknown` as inconclusive. |
| `--horn-bmc-solver-timeout=SEC` | Per solver check for the generic BMC route. Zero disables this limit. Direct Z3 and Path BMC warn that they ignore it. |

[FACT] In propagation-only mode the defaults are 10,000 propagations and 2,000,000 updates. An explicit value overrides the corresponding limit. Setting both to zero removes both step limits. A solver timeout does not automatically remove those limits. The vacuity solver does not inherit the monolithic BMC timeout. Keep a finite step budget for it.

[FACT] The generic API takes milliseconds. Z3 uses its timeout parameter. Bitwuzla polls a terminator, so a long phase can exceed the deadline. With a limit on a quantified query, the adapter first tries the check in a child process. A child without a decision yields `unknown`. After a decision the parent checks again to obtain its own model or core. This can duplicate work and gives no hard bound on end-to-end runtime. See the [timeout study](journal/2026-11/2026-11-26-step-2.2-time-limit.md).

### Vacuity and memory

```sh
sea bpf -m64 --bmc=opsem --horn-bmc-solver=smt-bw \
  --horn-bv2-vacuity-check=all --horn-bv2-vacuity-solver=smt-bw \
  "$SRC/test/opsem2/verifier_assert_if_sat.01.c"
```

[OBS 2026-12-21] This deliberate failure printed `vacuity passed (sat)` followed by `assertion failed (sat)`. The first query asks whether the assertion is reachable with its antecedent true. The second asks if the consequent can fail there. Both queries have a witness in this example. The [test program](https://github.com/MidVC/seahorn/blob/5665f07cfa4bb73120c33b8215f97574d7319da3/test/opsem2/verifier_assert_if_sat.01.c) fixes `a = 5` and `b = 10`, then checks that `a = 5` implies `b != 10`.

[FACT] `--horn-bv2-vacuity-solver` independently selects `z3` (default), `smt-z3` or `smt-bw`. The vacuity option ending in `-inc` reuses constraints between the reachability and assertion queries. The single-loop driver has a separate purpose. For experiments with [memory representations](journal/2026-11/2026-11-26-step-2.1-struct-memory-models.md), add the appropriate option to a monolithic command.

| Option | Representation or check |
| --- | --- |
| Default | Array memory using reads and stores. |
| `--horn-bv2-lambdas` | Functional updates. Equality at a control-flow merge can introduce a quantifier. |
| `--horn-bv2-widemem`, `--horn-bv2-extra-widemem` or `--horn-bv2-fatmem` | Alternative pointer and memory representations tested separately. |
| `--horn-bv2-extra-widemem --horn-bv2-tracking-mem` | Extra-wide memory with tracking. Tracking alone left the default memory manager in the study. |

### Explain an unsatisfiable query

```sh
sea bpf -m64 --bmc=opsem --bound=8 --horn-bmc-solver=smt-bw \
  --log=bmc_core --horn-bmc-check-core=core.log safe.c
sea bpf -m64 --bmc=opsem --bound=8 --horn-bmc-solver=smt-bw \
  --log=bmc_itp --horn-bmc-check-itp=itp.log safe.c
cat core.log itp.log
```

[OBS 2026-12-21] Both runs printed `unsat`. The core checker reported `CORE-UNSAT 2 of 7`. The two relevant constraints were `x < 100` and `x = 0xffffffff`. The latter is what remains of the failed assertion after optimization. The interpolant checker reported `ITP-OK 1`. This short example has only a trivial cut with interpolant `false`.

[FACT] An **assertion core** is a subset of the submitted constraints that is contradictory by itself. It need not be the smallest subset. The adapter retries with core production enabled, then confirms the subset in a fresh solver. This differs from `unsat_core` on temporary assumptions, where the permanent assertions stay in force. `--horn-bmc-core-timeout` limits the extra checks.

[FACT] A **Craig interpolant** at a split of an unsatisfiable formula `A ∧ B` uses symbols shared by `A` and `B`. It follows from `A` and contradicts `B`. SeaHorn groups constraints by block, requests a sequence, checks each transition from true to false and checks symbol sharing. The Z3 validator also tests the prefix and suffix at each cut. This feature is experimental. `--horn-bmc-itp-timeout` limits solver checks, although Bitwuzla may spend time computing interpolants outside those checks. The core and interpolation limits default to 60 seconds per check, subject to a smaller active solver limit.

### Export the Boolean problem

```sh
sea bpf -m64 --bmc=opsem --bound=8 --horn-bmc-solver=smt-bw \
  --horn-bw-write-cnf=loop.cnf --horn-bw-write-aiger=loop.aag \
  --horn-bw-check-bitblast=export.log loop.c
cat export.log
```

[OBS 2026-12-21] With AIGER enabled we obtained `CNF-OK` and `AIG-OK` for an exact satisfiable export. The DIMACS file contained 328 variables and 543 clauses. The `.aag` file is an ASCII AND-inverter graph. Use `.aig` for binary AIGER. For a CNF-only installation omit the AIGER request.

[FACT] A separate solver writes temporary files. The engine rejects incomplete exports and contradictory decisions. A complete pure bit-vector bit-blast can be exact. For arrays, functions or quantifiers, an abstraction retained after a decision supports a claim about satisfiability only. Do not infer a correspondence between individual Boolean assignments and C variables. Some queries are solved before any bit-blasting occurs. The core, interpolation and export requests above apply to ordinary monolithic BMC. The incremental driver warns and skips them.

## How the implementation works

[FACT] The implementation follows the path from a C assertion to a solver query and back to a replayable trace. The key separation is between the program model, which the two solvers share, and each solver's translation of that model.

```text
C + SeaHorn assertions
    -> Clang and SeaHorn preprocessing
    -> LLVM control flow, memory and verification conditions
    -> SeaHorn Expr graph describing an error
    -> solver::Solver -> Bitwuzla terms -> check
    -> verdict, model or explanation
    -> LLVM counterexample harness -> native replay
```

### Engineering sequence

[OBS 2026-12-21] The following milestones summarize the [session record](sessions.md). Dates identify the work period. The linked journals retain the criteria, failed attempts and later corrections.

| Period | What changed and why |
| --- | --- |
| Oct 2–21 · 0 and 1.1–1.2 | Established the [generic Z3 baseline](journal/2026-10/2026-10-02-bootstrap-and-z3-baseline.md), linked a standalone Bitwuzla program, added optional discovery and solver selection, and fixed the [test option forwarding](journal/2026-10/2026-10-21-ci-opsem-opts-fix.md). |
| Oct 22–30 · 1.3–1.4 | [Reverted the first large adapter](journal/2026-10/2026-10-29-revert-encoder-and-adapter.md) while keeping the build and selectors. Rebuilt from a [small Boolean and bit-vector query](journal/2026-10/2026-10-29-step-1.3-smallest-working-example.md), then added [bit-vector operations](journal/2026-10/2026-10-30-step-1.4-bit-vector-operators.md). |
| Nov 8–19 · 1.5–1.10 | Added [models and traces](journal/2026-11/2026-11-10-step-1.5-models-and-traces.md), [arrays](journal/2026-11/2026-11-10-step-1.6-memory-as-arrays.md), [lambdas and binders](journal/2026-11/2026-11-12-step-1.7-lambdas-and-binders.md), [scopes, assumptions, cores and dumps](journal/2026-11/2026-11-18-step-1.8-rest-of-the-interface.md), then [regression and native checks](journal/2026-11/2026-11-19-steps-1.9-1.10-regression-and-soundness.md). |
| Nov 24–Dec 1 · 2 | Added [dedicated CI](journal/2026-11/2026-11-24-ci-runs-bitwuzla-tests.md), verified the struct memory configurations, introduced generic timeouts and enabled the [vacuity solver choice](journal/2026-11/2026-11-27-step-2.3-vacuity-solver.md). |
| Dec 1–7 · 3.1–3.2 and 4.1 | Added [option validation](journal/2026-12/2026-12-01-step-3.1-engine-options.md) and [bounded local search](journal/2026-12/2026-12-01-step-3.2-local-search.md). Ran the first benchmark campaign and investigated disagreements with benchmark labels. |
| Dec 16–18 · 3.3–3.8 | Added cores of assertions, interpolation, Boolean export, quantified model recovery and incremental BMC. Surveyed floating point. Published benchmark scripts and the [combined verification](journal/2026-12/2026-12-18-phase-3-verification.md). |
| Dec 20–21 · handover | Documented the implemented repairs and open investigations separately. Checked the published results and examples against the local builds. |

### Source map and correctness conditions

[FACT] All paths in this table refer to `bitwuzla-support` at `5665f07c`. The [original API study](durable/generic-solver-interface-contract.md) describes the starting point. The current [interface](https://github.com/MidVC/seahorn/blob/5665f07cfa4bb73120c33b8215f97574d7319da3/include/seahorn/Expr/Smt/Solver.hh) includes the later additions.

| Component | Responsibility |
| --- | --- |
| [Python commands](https://github.com/MidVC/seahorn/blob/5665f07cfa4bb73120c33b8215f97574d7319da3/py/sea/commands.py) and [BMC pass](https://github.com/MidVC/seahorn/blob/5665f07cfa4bb73120c33b8215f97574d7319da3/lib/seahorn/BmcPass.cc) | Select the pipeline, decide whether to unroll, validate the loop shape and select the solver. |
| [Bit-vector operational semantics](https://github.com/MidVC/seahorn/blob/5665f07cfa4bb73120c33b8215f97574d7319da3/lib/seahorn/BvOpSem2.cc) and [verification condition generation](https://github.com/MidVC/seahorn/blob/5665f07cfa4bb73120c33b8215f97574d7319da3/lib/seahorn/VCGen.cc) | Convert LLVM behavior and memory effects into assertions over SeaHorn expressions. |
| [Generic BMC engine](https://github.com/MidVC/seahorn/blob/5665f07cfa4bb73120c33b8215f97574d7319da3/lib/seahorn/SolverBmc.cc) | Submit constraints, solve, extract traces, confirm incremental candidates and request optional outputs. |
| [Marshaller](https://github.com/MidVC/seahorn/blob/5665f07cfa4bb73120c33b8215f97574d7319da3/lib/seahorn/Smt/MarshalBitwuzla.cc) | Translate sorts and expression graphs to Bitwuzla terms, and decode supported terms back to SeaHorn. |
| [Solver adapter](https://github.com/MidVC/seahorn/blob/5665f07cfa4bb73120c33b8215f97574d7319da3/lib/seahorn/Smt/BitwuzlaSolverImpl.cc) and [model view](https://github.com/MidVC/seahorn/blob/5665f07cfa4bb73120c33b8215f97574d7319da3/lib/seahorn/Smt/BitwuzlaModelImpl.cc) | Manage search options, solver lifetime, scopes, assumptions, models, timeouts, core production and exceptional states. |
| [Encoding checker](https://github.com/MidVC/seahorn/blob/5665f07cfa4bb73120c33b8215f97574d7319da3/lib/seahorn/Smt/BitwuzlaEncodingCheck.cc), [SMT-LIB writer](https://github.com/MidVC/seahorn/blob/5665f07cfa4bb73120c33b8215f97574d7319da3/lib/seahorn/Smt/BitwuzlaSmtLib.cc) and [Boolean files](https://github.com/MidVC/seahorn/blob/5665f07cfa4bb73120c33b8215f97574d7319da3/lib/seahorn/BitblastFiles.cc) | Validate translations, serialize the current assertions, check DIMACS and reconstruct clauses from AIGER for comparison. |
| [Unit and differential tests](https://github.com/MidVC/seahorn/blob/5665f07cfa4bb73120c33b8215f97574d7319da3/units/units_bitwuzla.cpp) | Exercise the interface directly, generate formulas and solver scripts, compare with Z3, and verify the optional outputs. |

[FACT] **Encoding.** The marshaller distinguishes Booleans from one-bit vectors and preserves widths, signedness of operations, operand counts and sharing. The implementation covers arithmetic, signed and unsigned comparisons and division, remainders, shifts, concatenation, extraction, extensions, fixed rotations, overflow predicates, arrays, functional updates and supported binders. Binary operators reject extra arguments. Unsupported forms, including unbounded integer and real sorts, must not silently lose a constraint. The adapter remembers a failed assertion so a later check cannot answer on a weakened query. Diagnostics avoid expanding a shared expression into an exponentially larger tree.

[FACT] **State and scope.** A successful `add` means the assertion was accepted. It says nothing about satisfiability. A check under assumptions affects that query. An unsat assumption core returns the original expressions once each in input order so downstream consumers retain their identities. The solver can rebuild its current assertions with their scope boundaries when the first assumption check enables core production. A thrown check can leave assumptions asserted in Bitwuzla 0.9.1. The adapter reports the error and refuses later checks with `unknown` until `reset()`. A pop without a matching push also invalidates the state.

[FACT] **Models.** A model belongs to a particular solver generation. A later check, change of assertions, reset or destruction invalidates that view. A missing or unreliable value becomes `nondet()`. Guards also cover equalities involving narrow-index arrays, where Bitwuzla can produce an incorrect model value if stores cover the entire domain. The guards follow scopes and temporary assumptions. These are distinct from an undecided solver verdict.

[FACT] **Quantified memory.** At a control-flow join, equality between functions can become pointwise equality under a universal quantifier. Initially every model value was suppressed in this situation. Inspecting Bitwuzla showed that extra solving for model construction can finish before `check_sat` returns. Reading eligible scalars from that final model recovered the condition and indices needed to replay a conditional-store failure. A term containing a quantifier or an unsafe equality can still be withheld. See the [corrected reasoning](journal/2026-12/2026-12-18-lambda-model-proposal-superseded.md) and [quantified model tests](journal/2026-12/2026-12-17-step-3.6-quantified-bv.md).

[FACT] **Memory and serialization.** SeaHorn generally simplifies field selection on its internal struct registers before submitting constraints. The tested wide and fat memory modes therefore required coverage and safe rejection of leaked struct terms. The SMT-LIB writer records assertions in their active scopes, reduces applied lambdas, disambiguates names and shares repeated closed terms. It prints the asserted problem even if preprocessing has eliminated it internally. A dump following an assumption check does not by itself replay the temporary assumptions.

### Why incremental checking needs a separate oracle

[FACT] The [incremental design and review](journal/2026-12/2026-12-17-step-3.8-incremental-bmc.md) checks bound zero separately. At visit `k` the permanent solver state describes entry and the path prefix through that visit. The driver tests a candidate exit in temporary state. A fresh engine confirms a candidate failure and supplies its model. If all exits through `K` are impossible, the answer is bounded unless the prefix for visit `K+1` is itself unreachable.

[OBS 2026-12-18] Two reviews exposed cases where a copied store left other state changed, where incoming values at a merge were mixed, and where instruction or filtering choices could misrepresent a branch. The repaired driver isolates the supported cases and rejects unsafe shapes, including multiple loop heads. Comparing against a restart only at visited bounds can miss a premature stop. Independently enumerating small transition systems also tests the last visit and the completeness claim.

### A small test for someone extending the adapter

[FACT] The [solver contract](durable/generic-solver-interface-contract.md#acceptance-checkpoint) can be exercised without compiling a C program. The value 255 below follows from arithmetic modulo 256.

| Operation on an 8-bit `x` | Required observation |
| --- | --- |
| Add `x + 1 = 0`, check and read the model | `SAT`, with `x = 255`. Compare the result enum explicitly because `SAT` has numeric value zero. |
| Push a scope, add `x = 0` and check | `UNSAT`. The previous model is no longer valid. |
| Pop and check again | `SAT`. The temporary constraint is gone. |
| Check under the assumption `x = 0` | `UNSAT`. The returned assumption core must contain the original assumption expression. |
| Check again without assumptions | `SAT`. No assumption has leaked. |
| Reset, add `x = 0` and check | `SAT`. The original addition constraint is gone. |

## Verification methods and evidence

[FACT] The central question was whether a solver answer supports the claim made about the program. The project used the following complementary tests. [Verification tools](journal/2026-11/2026-11-10-verification-tools.md) and the individual journals retain the original criteria and any exceptions.

| Layer | Method | Failure it can expose |
| --- | --- | --- |
| Expression | Exhaustively compare small-width results where tractable. Generate well-typed random expressions, evaluate models and ask Z3 whether the translations can differ. | Wrong width, signed operation, missing argument, binder capture or wrong value. |
| Stateful interface | Generate scripts of assertions, checks, scopes, assumptions, core requests and resets. Check core membership, order and unsatisfiability. | A stale model, leaked constraint or incorrectly restored scope. |
| Program | Compare both routes on SeaHorn suites. Generate C programs with finite input domains, execute them natively and replay solver witnesses. | A shared front-end error, an unrealizable witness or an incorrect definite verdict. |
| Optional outputs | Check cores in fresh solvers, verify interpolant implications and shared symbols, compare DIMACS and AIGER satisfiability with Z3. | An invalid explanation or incomplete file even when the original answer is right. |
| Test reliability | Use deliberately invalid copies of logs as negative controls, review boundary cases, run UBSan and Guard Malloc, and inspect missed coverage. | A checker that accepts bad evidence or a test that never exercised the requested feature. |

### Tests available with the checkout

[FACT] Run the compiled unit binary and the LLVM lit suites from a disposable working directory after installation. The example uses `lit` on PATH. The project used lit 23.1.3. Follow the [CI workflow](https://github.com/MidVC/seahorn/blob/5665f07cfa4bb73120c33b8215f97574d7319da3/.github/workflows/test-seahorn-docker.yml) for the complete output and selector checks.

```sh
BITWUZLA_FUZZ_OPT_N=300 "$BLD/units/units_bitwuzla"
lit -j 3 -a -D opsem_opts=--horn-bmc-solver=smt-bw \
  --filter-out 'calloc\.0[12]\.ll' "$SRC/test/opsem" > opsem.log 2>&1
lit -j 3 -a -D opsem_opts=--horn-bmc-solver=smt-bw \
  "$SRC/test/opsem2" > opsem2.log 2>&1
tail -n 8 opsem.log
tail -n 8 opsem2.log
```

[OBS 2026-12-21] The command above ran **75/75** unit cases and **27,489 assertions** with the default generator size. The lit run produced 127 passes, one expected failure and two exclusions in `opsem`, and 50 passes in `opsem2`. Remove the filter to expose the two constant-array cases. Use `BITWUZLA_FUZZ_N=2000 BITWUZLA_FUZZ_SEED=1 BITWUZLA_FUZZ_OPT_N=300` for the larger unit workload used in combined verification. Timing-sensitive counts can vary. Check that solving commands in the logs actually contain `--horn-bmc-solver=smt-bw`.

### What the successive runs established

[OBS 2026-10-14] On the [initial comparison](journal/2026-10/2026-10-14-lit-baselines.md) at `839a3d57` both Z3 routes gave 125 passes plus one expected failure in `opsem` and 50 passes in the locally corrected `opsem2` suite. This also exposed test configuration paths that silently dropped solver options.

[OBS 2026-11-19] The [Phase 1 campaign](journal/2026-11/2026-11-19-steps-1.9-1.10-regression-and-soundness.md) tested 4,500 generated C programs, including 200 with sanitizers. Bitwuzla had 3,980 correct decisions, 513 early front-end discharges and seven unknowns. No wrong definite result appeared. Of 2,774 satisfiable cases, 2,652 harnesses reached the error. The other 122 exposed the earlier lambda-memory limitation. The later repair was checked on focused examples. The original 122 are not counted as successful replays.

[OBS 2026-12-02] With propagation alone, the [local search study](journal/2026-12/2026-12-01-step-3.2-local-search.md) found 122 of 126 known failures in the operational-semantics suites and 110 of 166 failures among 300 generated programs. The budget trades completeness for bounded search. No conflicting definite result was observed. A parallel portfolio was left for future measurement.

[OBS 2026-12-18] The [combined run](journal/2026-12/2026-12-18-phase-3-verification.md) at `fb62b03e` passed **26 checks** with one informational coverage row. Its larger unit workload made 110,964 assertions. The test oracle explicitly accounts for two known raw lit failures. See the full report for the earlier failed runs and the corrected option expectations, sleep-sensitive timing and script sample size.

| Check | Outcome on the combined work |
| --- | --- |
| Command comparison | Of 300 commands, 296 agreed. Bitwuzla returned `unknown` on two `calloc` cases involving constant arrays. Neither route produced a solver verdict on two `nham.1.ll` commands. All 3,138 checked translations agreed. |
| Memory modes | The 22 example traces replayed in each of the wide, extra-wide, fat and tracking configurations. A pointer-vector case with an unsupported struct term returned `unknown`. |
| Vacuity and options | On `opsem2`, the two generic solvers matched the reference across 55 commands with 15 assertion report lines. The options suite checked 57 settings and rejected all 15 invalid control logs. |
| Limits | With five-second deadlines both generic solvers returned `unknown` on the hard factorization example. With a 60-second limit the suite comparison matched the unlimited run. |
| Generated C | Of 300 programs, Bitwuzla decided 270, the front end discharged 29 and one was unknown. All 173 generated Bitwuzla error harnesses reached the error. |
| [Assertion cores](journal/2026-12/2026-12-16-step-3.3-assertion-cores.md) | 171 cores. Z3 confirmed 170 within 60 seconds and the remaining one in an 88.3-second standalone replay. |
| [Craig interpolation](journal/2026-12/2026-12-16-step-3.4-interpolants.md) | Z3 confirmed 167 sequences. Four unsupported requests were declined. |
| [CNF and AIGER](journal/2026-12/2026-12-17-step-3.5-cnf-aiger.md) | Z3 confirmed 197 pairs, 100 exact and 97 from decided abstractions. Of 101 refusals, 99 had no bit-blast and two had an undecided abstraction. |
| Counterexamples | 22/22 example replays, including the conditional store merged in lambda mode. |
| Negative controls | The core, interpolation and Boolean export checkers rejected 36/36, 36/36 and 75/75 invalid outputs, respectively. |
| Instrumentation | UBSan found zero reports in the checked runs. Guard Malloc passed the units. [Line coverage](journal/2026-12/2026-12-18-phase-3-coverage.md) was 2,782/2,933 lines (94.85%) in seven selected C++ files. LLVM issued profile warnings. Treat this as an estimate for those files. |

[OBS 2026-12-18] The [post-formatting CI run](https://github.com/seahorn/seahorn/actions/runs/50373201417) and local checks on `5665f07c` are separate from that combined run. The local rerun passed 75 unit cases with 110,951 assertions and repeated all 1,072 independent bound checks successfully.

[OBS 2026-12-18] Earlier fault-injection runs measured the sensitivity of particular test versions. For example the [December 6 summary](results/verify-2026-12-06-2316-95567415-summary.md) records 382 of 405 detected at `95567415`, with the remaining cases explained. The final combined procedure retained the functional checks, review, negative controls and independent enumeration. It did not run new source mutations. Earlier scores do not apply to the submitted revision.

### Incremental results

[OBS 2026-12-18] [Independent enumeration](journal/2026-12/2026-12-17-step-3.8-incremental-bmc.md) covered 224 solver/mode runs and 1,072 bound checks. Every input ran in both modes with both solvers. All results matched, including the distinction between a bounded and a complete result. In a separate 150-program experiment, 14 inputs finished in the front end. The other 136 produced the following results.

| Solver | Sat | Unsat | Unknown |
| --- | ---: | ---: | ---: |
| Bitwuzla | 101 | 35 | 0 |
| Z3 | 99 | 31 | 6 |

[OBS 2026-12-18] All 200 harnesses reproduced the error. No decided result contradicted native execution. Of 571 nonzero bound comparisons, 126 were sat on both sides, 439 unsat on both, four unknown on both and two inconclusive on one side. The measured totals were **157.4 s incremental** and **135.4 s restarted**. Six inconclusive comparisons account for much of the difference. The generated programs alternated modes, so each mode saw different programs. The timers omit final confirmation. Use a matched end-to-end experiment before ranking the modes.

## Benchmark design and results

[OBS 2026-12-03] The [campaign journal](journal/2026-12/2026-12-02-step-4.1-benchmarks.md) records the design, criteria, corrections and results. The research question was whether changing the solver behind SeaHorn's bit-vector query changes which programs it can decide within a fixed budget. This was one campaign on `95567415`. It does not evaluate the later incremental or optional output features.

### Protocol

[OBS 2026-12-03] We fixed the set before timing using the [manifest](results/bench-2026-12-02-95567415/manifest-svcomp26.tsv). It contains 49 BitVectors and 440 Arrays tasks from SV-COMP 2026 ReachSafety, 353 AWS C Common tasks from SoftwareSystems, and one extra generated C program, [p0046](bench/p0046.c). That is 842 SV-COMP tasks plus one diagnostic case. The manifest records expected verdicts, platform information and input hashes.

1. Compile for the benchmark's declared data model and target, then prepare each task once with the bounded front end at bound 50. This avoids measuring different input bitcode for the same task. Front-end preparation succeeded for 828 tasks. Eleven timed out and four failed.
2. Run the three default solver routes on the prepared inputs, with the order recorded in [`timed.tsv`](results/bench-2026-12-02-95567415/timed.tsv). Use one timed process at a time, a 120 s wall limit and a 12 GB resident-memory guard. The machine was an Apple M5 with 10 cores and 24 GB RAM. Another process occupied one core during the timed pass.
3. Count only successful runs with a single definite verdict. A timeout, memory kill, error, `unknown`, early front-end discharge or missing answer does not count as solved. A process that crashes after printing a verdict still counts as an error.
4. In separate runs, check formula translations and models with a 300 s limit. Give generic Z3 600 s for each task that only Bitwuzla solved. Repeat a 50-task subset on all three routes. Timing excludes those extra validation runs.

### What changed with the solver

[OBS 2026-12-21] Recomputed from [classifications](results/bench-2026-12-02-95567415/classes.txt) and [timed runs](results/bench-2026-12-02-95567415/timed.tsv). Both Z3 routes had the same classification on every task.

| Group | Tasks | Bitwuzla solved | Each Z3 route solved | Difference |
| --- | ---: | ---: | ---: | ---: |
| AWS C Common | 353 | 315 | 288 | +27 |
| Arrays | 440 | 330 | 331 | −1 |
| BitVectors | 49 | 39 | 39 | 0 |
| p0046 | 1 | 0 | 1 | −1 |
| **Total** | **843** | **684** | **659** | **+25** |

| Route | Sat | Unsat | Timeout | Error | Discharged | Front end failed or timed out |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `smt-bw` | 262 | 422 | 83 | 23 | 38 | 15 |
| `smt-z3` | 236 | 423 | 110 | 21 | 38 | 15 |
| `z3` | 236 | 423 | 110 | 21 | 38 | 15 |

[OBS 2026-12-03] Bitwuzla solved **37** tasks that neither Z3 route solved in time. Z3 solved **12** that Bitwuzla missed. All 37 extra Bitwuzla answers matched their benchmark labels. At 600 seconds generic Z3 [confirmed 11 and timed out on 26](results/bench-2026-12-02-95567415/confirm.tsv). A timeout leaves those 26 without an independent Z3 verdict.

[OBS 2026-12-03] The [formula pass](results/bench-2026-12-02-95567415/formulas.tsv) reported 2,036,247 matching translations, no mismatches and no undecided comparisons. Forty-five runs produced no check file. The [model pass](results/bench-2026-12-02-95567415/models.tsv) reran the 262 timed Bitwuzla `sat` cases with model checking enabled. All returned `sat` again with no model check failure. Across all passes, including the repeat, there were 3,076 definite answers on 697 distinct tasks and no task with both `sat` and `unsat`.

### Timing and repeatability

[OBS 2026-12-03] The totals below sum SeaHorn's `BMC.solve` CPU seconds on the **647 tasks all three solved**. They exclude front-end time, the timeouts and the tasks solved by only one side. Comparing the same tasks avoids rewarding a solver for giving up early on a difficult task.

| Common solves | Count | Bitwuzla | Generic Z3 | Direct Z3 |
| --- | ---: | ---: | ---: | ---: |
| AWS | 288 | 59.5 s | 94.4 s | 98.0 s |
| Arrays | 320 | 488.9 s | 446.6 s | 448.3 s |
| BitVectors | 39 | 71.9 s | 92.9 s | 92.8 s |
| **All** | **647** | **620.3 s** | **633.9 s** | **639.2 s** |

[OBS 2026-12-03] On 589 common tasks both generic routes took less than one second. Of the other 58, Bitwuzla was faster on 39. Some large losses dominate the Arrays total. For example, `array-fpi/sina4` took 95.6 s with Bitwuzla and 5.3 s with generic Z3. The clearest advantage in this experiment was solving more AWS tasks within the budget. There is insufficient evidence for a general speed advantage.

[OBS 2026-12-03] **The repeatability criterion failed.** Among 93 pairs with at least one second in both runs, the median relative difference was 1.4%, below the 10% threshold. Four solver/task pairs finished only once, well below the required 90 seconds in their successful run. Both Z3 routes solved p0046 in 1.56 s and then timed out. Both solved `aws_priority_queue_s_sift_up_harness` in 34–38 s and then hit the memory guard. Formula ordering can affect search, and macOS compression changes resident memory. The [repeat table](results/bench-2026-12-02-95567415/repeat.tsv) and [failure report](results/bench-2026-12-02-95567415/check-repeat.txt) preserve these cases.

### Where agreement was insufficient

[OBS 2026-12-03] There were 43 tasks labelled safe with a `sat` result. The checker found unhandled-instruction evidence for 23, symbolic-length memory operations for five, and [individual investigations](results/bench-2026-12-02-95567415/bench_explained.tsv) for 15. Those 15 involved lost constraints on a branch, the treatment of overflow checks or reads of unwritten memory. The investigation compared a focused change against an unchanged or capped control. The classifier's evidence flags identify where to investigate. They do not prove a unique cause.

[OBS 2026-12-03] There were also 62 bounded `unsat` results on tasks labelled unsafe, shared by the three solvers. A witness can require more than the chosen bound. The result says that the submitted bounded formula has no witness. It cannot by itself settle the benchmark's unbounded property. See the [complete checker output](results/bench-2026-12-02-95567415/check-untimed.txt).

## Reproduce the benchmark

### Recompute the headline results from this repository

[OBS 2026-12-21] Run from the root of this notes checkout with Python 3. This needs only the public tables. It checks the row keys and absence of opposite definite verdicts, then sums solver time on the common set.

```sh
python3 -I - <<'PY'
import csv
from collections import Counter
from pathlib import Path
d = Path("results/bench-2026-12-02-95567415")
with (d / "classes.txt").open() as f:
    verdict = {(i, s): v for i, s, v in csv.reader(f, delimiter="\t")}
with (d / "timed.tsv").open() as f:
    rows = list(csv.DictReader(f, delimiter="\t"))
solvers = ("smt-bw", "smt-z3", "z3")
tasks = {i for i, s in verdict}
assert len(tasks) == 843 and len(rows) == len(verdict) == 2529
assert {(r["id"], r["solver"]) for r in rows} == set(verdict)
assert all({"sat", "unsat"} - {verdict[i, s] for s in solvers} for i in tasks)
solved = {s: {i for i in tasks if verdict[i, s] in ("sat", "unsat")}
          for s in solvers}
common = set.intersection(*solved.values())
print("common", len(common))
for s in solvers:
    seconds = sum(float(r["solve"]) for r in rows
                  if r["solver"] == s and r["id"] in common)
    print(s, len(solved[s]), round(seconds, 1),
          Counter(verdict[i, s] for i in tasks))
print("BW only", len(solved["smt-bw"] - solved["smt-z3"] - solved["z3"]))
print("Z3 only", len((solved["smt-z3"] | solved["z3"]) - solved["smt-bw"]))
PY
```

Expected totals are 647 common, 684 for `smt-bw`, 659 for each Z3 route, 37 Bitwuzla-only and 12 Z3-only.

### Rerun the campaign

[FACT] For historical comparability use a **separate checkout and build** of `95567415` with the same compiler, Z3 and Bitwuzla versions. Use the build recipe above with that revision and a fresh work directory. The runner expects the binaries under `$SEAHORN_BUILDS/build/run/bin`. The [benchmark README](bench/README.md) documents subsets, resuming interrupted runs and machine requirements. The runner targets macOS. Linux needs changes to peak memory units and machine reporting.

[FACT] Begin in the notes repository after the historical build, with `WORK`, `SRC` and `LLVM` pointing to that build's work directory, source checkout and LLVM prefix. The setup step fetches the pinned SV-COMP input subset. The checker needs the manifest **beside those fetched inputs** and the output directory with its raw logs. A copy of the manifest in the published results folder alone cannot satisfy its file checks.

```sh
export SEAHORN_BUILDS="$WORK"
export SEAHORN_SRC="$SRC"
export LLVM_BIN="$LLVM/bin"
DATA="$PWD/results/bench-2026-12-02-95567415"
export OUT="$SEAHORN_BUILDS/results/reproduction-95567415"
bash bench/setup.sh
bash bench/run_bench.sh
python3 -I bench/bench_check.py "$SEAHORN_BUILDS/bench/manifest-svcomp26.tsv" "$OUT" \
  --limit 120 --explained "$DATA/bench_explained.tsv" \
  --formulas formulas --models models --slow-limit 300 \
  --confirm confirm --confirm-limit 600
```

[OBS 2026-12-21] Append `--repeat repeat` to the checker invocation to include the repeatability criterion. With the original evidence, the first invocation gave `BENCH PASS` and the second gave `BENCH FAIL (4 problems)`. Both matched the published reports after shortening the home-directory path. This was a recheck of saved evidence. The [December 16 reproduction](bench/README.md#comparing-with-the-published-run) regenerated the manifest byte for byte and reran four sample tasks. Neither check constitutes a second full campaign.

[FACT] The [results guide](results/README.md) describes the retained TSV columns and the files omitted for size or licensing reasons. The raw logs, rewritten tasks, formulas and supporting examples total roughly 465 MB and stayed on the original machine. The local combined verification driver and additional program generators are separate from the public benchmark scripts. The [exact local invocation](journal/2026-12/2026-12-18-phase-3-verification.md#reproduction) documents how the combined results were produced in that workspace.

## Upstream contributions and findings

[OBS 2026-12-21] Three PRs represent different parts of the work. The main backend remains under review. The first two changes merged independently.

| PR | Contribution |
| --- | --- |
| [SeaHorn #601](https://github.com/seahorn/seahorn/pull/601) | Fixed the CI option key and forwarding to `opsem2` so test commands actually exercise the selected solver. |
| [SeaHorn #614](https://github.com/seahorn/seahorn/pull/614) | Normalized the buildpack image owner and made the test workflow fall back to the upstream image on forks. |
| [SeaHorn #618](https://github.com/seahorn/seahorn/pull/618) | Optional Bitwuzla integration, models, diagnostics, limits, vacuity checks, solver options, optional outputs, incremental driver, tests and CI. |

[FACT] The [Bitwuzla CI job](https://github.com/MidVC/seahorn/blob/5665f07cfa4bb73120c33b8215f97574d7319da3/.github/workflows/test-seahorn-docker.yml) builds and caches Bitwuzla 0.9.1 and Z3 5.1.0. It checks library loading, runs the adapter tests and checks the actual lit commands for the solver flag. The image's older Z3 lacked predicates used in differential testing and disagreed with exact arithmetic for some small signed products. The standard job remains separate.

### Changes implemented in the PR

[OBS 2026-12-20] Eleven reports link the relevant code and regression checks. The issue numbers track work in the PR. They do not imply release or merge.

| Area | Changes |
| --- | --- |
| Configuration and encoding | [Minimum version without package metadata](https://github.com/seahorn/seahorn/issues/638), [operator arity](https://github.com/seahorn/seahorn/issues/636), [preserving the rejected expression](https://github.com/seahorn/seahorn/issues/637), [bounded diagnostics for shared terms](https://github.com/seahorn/seahorn/issues/639) |
| State and search | [Reset after a thrown check](https://github.com/seahorn/seahorn/issues/642), [finite default local search](https://github.com/seahorn/seahorn/issues/643) |
| Counterexamples | [Guard narrow arrays](https://github.com/seahorn/seahorn/issues/646), [recover quantified model inputs](https://github.com/seahorn/seahorn/issues/644) |
| Test reliability | [Cross-platform seeded generation](https://github.com/seahorn/seahorn/issues/640), [temporary assumption guards](https://github.com/seahorn/seahorn/issues/641), [isolate the Z3 5.1.0 retry assertion](https://github.com/seahorn/seahorn/issues/645) |

[OBS 2026-12-01] The differential checker caught a separate [three-operand multiplication and XOR problem](https://github.com/seahorn/seahorn/issues/622). Under simplification, losing an operand before the final solver call could affect every backend. Upstream [PR #623](https://github.com/seahorn/seahorn/pull/623) repaired the Z3 and Yices marshallers. I updated the [regression expectations](journal/2026-12/2026-12-01-upstream-622-fix-merged.md) to require both three-operand expressions to agree.

### Findings outside the backend

[OBS 2026-12-21] These SeaHorn reports remained open when this report was prepared. The linked issues contain the reproducers and the affected configurations.

| Report | Why it matters |
| --- | --- |
| [#625](https://github.com/seahorn/seahorn/issues/625) | Missing semantics for LLVM intrinsics including `llvm.abs` can create spurious errors. |
| [#626](https://github.com/seahorn/seahorn/issues/626) | Removing overflow checks in the default front end can hide reachable failures. |
| [#627](https://github.com/seahorn/seahorn/issues/627) | An assembly compiler barrier modeled on x86 can leave a result unconstrained on other targets. |
| [#628](https://github.com/seahorn/seahorn/issues/628) | Symbolic-length `memcpy` can miss errors or produce false alarms in the default and lambda memory models. |
| [#629](https://github.com/seahorn/seahorn/issues/629) | A branch on `undef` can discard constraints built earlier, admitting infeasible executions. |
| [#630](https://github.com/seahorn/seahorn/issues/630) | Releasing a deep expression can overflow the stack after solving, losing buffered output. |
| [#631](https://github.com/seahorn/seahorn/issues/631) | An expression test rejected a different but equivalent Z3 simplification. Checking the XOR of the two predicates gave `unsat`. |
| [#632](https://github.com/seahorn/seahorn/issues/632) | A misspelled `--horn-` option can print help and exit successfully. Check the actual verdict as well as the exit code. |
| [#633](https://github.com/seahorn/seahorn/issues/633) | Declaration order in SMT-LIB dumps varies. [Sea-dsa #198](https://github.com/seahorn/sea-dsa/issues/198) covers a separate source of variation during construction. |
| [#634](https://github.com/seahorn/seahorn/issues/634) | The default image's Z3 4.8.9 disagreed with 135 signed multiplication overflow cases at widths 1–4. Wider program-level effects remain unestablished. |
| [#635](https://github.com/seahorn/seahorn/issues/635) | Buildpack publishing still needs owner normalization. Manifest lookup failures can also be mislabeled as missing images. |

[OBS 2026-12-20] Reads of unwritten memory require separate interpretation. Upstream treats uninitialized reads as undefined behavior. The earlier reports [#152](https://github.com/seahorn/seahorn/issues/152), [#501](https://github.com/seahorn/seahorn/issues/501) and [#541](https://github.com/seahorn/seahorn/issues/541) document that position. A stable nondeterministic initial memory policy would be a separate modeling choice.

## Limits and next experiments

[FACT] The submitted backend is for monolithic bit-vector BMC and the selectable vacuity checks. SeaHorn still uses Z3 for Horn solving and Spacer and in other direct clients. Path BMC, the MLIR route and unbounded integer or real arithmetic did not acquire a Bitwuzla backend. Floating point requires changes above the SMT layer.

[OPEN] Keep these limitations in mind when interpreting a run.

- **Counterexamples and memory.** Constant-array equalities can yield `unknown`. A trace may contain `nondet()` for an unreadable value. A vector operation on pointers with a struct memory model can still send an unsupported term to the encoder.
- **Timeouts and models.** Bitwuzla termination is cooperative. [Z3 model validity after an unscoped timeout](https://github.com/MidVC/seahorn-bitwuzla-notes/issues/2) remains a separate solver question. SeaHorn skips just the immediate retry model assertion on Z3 5.1.0 in one test. The retry verdict, post-pop model checks and Bitwuzla model checks remain. Production Z3 behavior is unchanged. The [lambda equality case](https://github.com/MidVC/seahorn-bitwuzla-notes/issues/1) is another reason to use more than a single reference solver.
- **Regression coverage.** The [four previously seed-dependent cases](loose-ends/parked.md#four-planted-bugs-are-caught-only-by-random-tests) concern the polarity of the equivalence check, existential binders, assumption-core order and core state after reset. A passing related unit test does not establish that a regression is caught independently of the generator.
- **Floating point.** The [survey](journal/2026-12/2026-12-17-step-3.7-floating-point-survey.md) considers full support on both solvers, a conservative fallback and a Bitwuzla-only implementation. Full support includes rounding, NaNs, LLVM conversions, memory layout and replay. No option has been implemented in this project.

[OBS 2026-12-18] Some original acceptance criteria were missed. The early struct-memory exercise inherited the lambda trace limitation. The vacuity study had no applicable checked assertions in one suite, and optimization split four generated assertions that were judged at program level after the run. A disabled-backend option test received help with a zero exit status. The local search timeout measured 4.99 CPU seconds against an original 5.0–6.0 s target. A later change to 4.8 s did not retroactively meet the first criterion. The benchmark repeat failed as described above, and four time-sensitive verification counts differed from the earlier run. See the [vacuity](journal/2026-11/2026-11-27-step-2.3-vacuity-solver.md), [options](journal/2026-12/2026-12-01-step-3.1-engine-options.md), [search](journal/2026-12/2026-12-01-step-3.2-local-search.md) and [benchmark](journal/2026-12/2026-12-02-step-4.1-benchmarks.md) records.

[OPEN] The following studies would resolve the main unanswered performance and engineering questions.

1. Run both incremental modes and fresh restarts on every selected program, including final confirmation and harness generation. Record wall time, solver CPU time, stop reason and first failing visit. Separate decided pairs from timeout pairs.
2. Compare default bit-blasting, `preprop` and several finite `prop` budgets on the same known failing programs. Measure time to the first replayable witness before considering parallel search.
3. Repeat with paired inputs, a documented memory metric and controlled machine load. Report timeouts, solved counts, peak memory, cactus curves and PAR-2, which charges a timeout twice the limit. Port the macOS-specific measurement code before comparing Linux results.
4. Retest solver-specific observations on current releases before escalating them upstream. The notes tracker separates [option validation](https://github.com/MidVC/seahorn-bitwuzla-notes/issues/3), [memory conversion](https://github.com/MidVC/seahorn-bitwuzla-notes/issues/4), [validation limits](https://github.com/MidVC/seahorn-bitwuzla-notes/issues/5), [exception recovery](https://github.com/MidVC/seahorn-bitwuzla-notes/issues/6) and a [local search progress hypothesis](https://github.com/MidVC/seahorn-bitwuzla-notes/issues/7).

[OPEN] The remaining [notes issues](https://github.com/MidVC/seahorn-bitwuzla-notes/issues) cover translation checks, installation compatibility, logging effective options, inactive settings, n-ary generation, vacuity diagnostics, budget precedence, optimized examples and memory measurement. The [research backlog](loose-ends/parked.md), [weekly synthesis](weekly/2026-W51.md) and [session index](sessions.md) provide the investigation history.
