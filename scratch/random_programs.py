#!/usr/bin/env python3
"""Plan step 1.10: random C programs, checked against the truth from native runs.

Each program reads one or two uint8_t inputs (nd_uint8()), computes with
8- to 64-bit unsigned and signed arithmetic, casts, branches and arrays
(with byte access to word arrays), and ends with one sassert. The truth,
"is the error reachable?", comes from compiling the same file natively and
running it on every input (at most 65,536): no SMT solver is involved.

For each program and each solver (smt-z3, smt-bw):
  1. `sea bpf --bmc=opsem` must answer sat exactly when the error is
     reachable (unknown is counted, never a pass for a wrong answer);
  2. a sat answer's `--cex` harness, built and run natively by `sea cex`,
     must reach the error;
  3. smt-bw runs with the formula check (--horn-bw-check-encoding): every
     formula must be SAME (UNDECIDED only with a quantifier).
Where both solvers answer sat, their traces' block sequences are compared;
where they differ, both harnesses must reach the error (2.).

The programs avoid undefined behaviour by construction: arithmetic in at
least 32 bits unsigned, divisors never 0, signed divisors positive, shift
amounts masked to the width, arrays initialised. The native build also
runs under UBSan with no recovery, so a program with undefined behaviour
stops the oracle and is counted (GEN-UB), never used.

Each program has a configuration: memory mode (default, or
--horn-bv2-lambdas), -O0 or -O3, one or two inputs, arrays or not, an
assume() or not. The constant K of the final `sassert(E != K)` is picked
from E's values on sample inputs (reachable) or at random (usually not).

Usage: python3 -I scratch/random_programs.py N SEED OUTDIR
Environment: SEAHORN_BUILDS (default ~/builds/seahorn), BUILD (default
build), JOBS (default 8), TIMEOUT (seconds per sea run, default 120),
SOLVERS (default "smt-z3 smt-bw"), NO_CHECK=1 (no formula check),
CEX_BUILD (the build whose `sea cex` links the harnesses; default BUILD:
a UBSan build's libsea-rt needs the UBSan runtime, which sea cex does not
link), BW_OPTS (plan 3.2: options added to the smt-bw runs, e.g.
--horn-bw-opt=bv-solver=prop; local search alone then answers unknown on
most safe programs, so such a run sets UNKNOWN_MAX_PCT too).

Besides the per-run checks, the run fails if smt-bw answers unknown (or
times out) on more than UNKNOWN_MAX_PCT (default 5) percent of its runs: a
change that makes Bitwuzla give up everywhere is safe but must not pass
(N5, 2026-11-19: a planted bug did exactly that). Known SeaHorn bug, not
a failure: opsem compares two i1 values with a bit-vector comparison
(`icmp ult i1`, parked 2026-11-19). Z3 then rejects the formula and seahorn
crashes; the smt-bw adapter refuses the same term and answers unknown. A
smt-z3 crash counts as this bug only when both logs name a bit-vector
comparison as the bad term; more than KNOWN_BUG_MAX_PCT (default 1) percent
of the programs fails the run. (Until plan 3.6 a lambda-mode harness with
no model values was excused; since 3.6 the model has values there, so every
smt-bw harness must reach the error, and one whose trace shows only nondet()
is counted as such.) A smt-bw run that answers and then exits non-zero fails (sea exits 0 after sat,
unsat and unknown). Review of 2026-11-19: each excuse is bounded.
VACUITY=1 (plan 2.3): each program also checks its final condition with
__VERIFIER_assert just before the sassert, and every run has
--horn-bv2-vacuity-check=all; odd-numbered programs add
--horn-bv2-vacuity-check-inc. smt-bw runs use --horn-bv2-vacuity-solver=smt-bw,
smt-z3 runs the default (z3). The programs and their truth are the same as
without VACUITY for the same seed. For every run, opsem's report lines must
be: "vacuity passed (sat)" exactly when some input passes the assume (else
"vacuity failed (unsat)" and nothing more), then "assertion passed (unsat)"
exactly when the error is unreachable, "assertion failed (sat)" exactly
when it is reachable. An unknown is counted, never passed; smt-bw's must
stay under UNKNOWN_MAX_PCT percent of its runs. Where both solvers decide,
their report lines must be equal.
Several assertion sites (added 2026-12-01, after the first full run; see
the plan 2.3 journal entry): -O3 can split the one __VERIFIER_assert into
several calls (one per path, some with the condition folded to true), so
a run prints a group of lines per site and the rule above cannot hold. Such
a run is judged per program, on what native runs can confirm, and counted
as VAC-MULTI-OK, not VAC-OK: each group is "vacuity passed (sat)" plus
its assertion line, or "vacuity failed (unsat|unknown)" alone; some site's
assertion fails (sat) exactly when the error is reachable, and none does
when it is not; some site's vacuity passes exactly when some input passes
the assume. Whether one particular copy is reachable is not checked (an
unreachable copy says "vacuity failed (unsat)"). Unknowns as above.
No --cex harnesses and no trace comparison
in this mode: SeaHorn's runtime library has no __VERIFIER_assert, so a
harness does not link (the run without VACUITY checks harnesses).
Writes OUTDIR/progs/pNNNN.c, OUTDIR/runs/*.log, OUTDIR/results.tsv and
prints a summary; exits non-zero if any check fails.
"""
import concurrent.futures
import os
import random
import re
import signal
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_traces  # noqa: E402  (trace_of; the same parsing as for the examples)

BUILDS = os.environ.get("SEAHORN_BUILDS", os.path.expanduser("~/builds/seahorn"))
BIN = os.path.join(BUILDS, os.environ.get("BUILD", "build"), "run", "bin")
LLVM = "/opt/homebrew/opt/llvm@18/bin"
ENV = dict(os.environ, PATH=BIN + ":" + LLVM + ":" + os.environ["PATH"])
CEX_BIN = os.path.join(BUILDS, os.environ.get("CEX_BUILD", os.environ.get("BUILD", "build")),
                       "run", "bin")
CEX_ENV = dict(os.environ, PATH=CEX_BIN + ":" + LLVM + ":" + os.environ["PATH"])
UNKNOWN_MAX_PCT = float(os.environ.get("UNKNOWN_MAX_PCT", "5"))
BW_OPTS = os.environ.get("BW_OPTS", "").split()
# -- sea keeps only its last --log, so a --log in BW_OPTS joins --log=cex
BW_LOGS = [o.split("=", 1)[1] for o in BW_OPTS if o.startswith("--log=")]
BW_OPTS = [o for o in BW_OPTS if not o.startswith("--log=")]
KNOWN_BUG_MAX_PCT = float(os.environ.get("KNOWN_BUG_MAX_PCT", "1"))
# -- the known SeaHorn bug (icmp on two i1 values): each solver's own refusal
Z3_ILL_SORTED = re.compile(r"failed to convert to z3: bv[us](?:lt|le|gt|ge)\(")
BW_ILL_SORTED = re.compile(r"term with unexpected sort at index \d+: bv[us](?:lt|le|gt|ge)\(")
SOLVERS = os.environ.get("SOLVERS", "smt-z3 smt-bw").split()
JOBS = int(os.environ.get("JOBS", "8"))
TIMEOUT = int(os.environ.get("TIMEOUT", "120"))
CHECK = os.environ.get("NO_CHECK") != "1"
VACUITY = os.environ.get("VACUITY") == "1"
# -- plan 2.3: reportDoAssert's lines (BvOpSem2.cc), without the
# -- "(BvOpSem2.cc:N)" suffix of debug builds
REPORT = re.compile(r"^(?:Info|Error): (vacuity|assertion) (passed|failed) "
                    r"\((sat|unsat|unknown)\)", re.M)
# -- the same lines with their site (the instruction), for programs where
# -- -O3 split the assertion into several calls
REPORT_SITE = re.compile(r"^(?:Info|Error): (?:vacuity|assertion) (?:passed|failed) "
                         r"\((?:sat|unsat|unknown)\)[ \t]*(.*?)"
                         r"(?:[ \t]*\(BvOpSem2\.cc:\d+\))?[ \t]*$", re.M)
REACHED = check_traces.REACHED
RAN = check_traces.RAN

# -- types: name -> (C type, width, signed C type)
TYPES = {"u8": ("uint8_t", 8, "int8_t"), "u16": ("uint16_t", 16, "int16_t"),
         "u32": ("uint32_t", 32, "int32_t"), "u64": ("uint64_t", 64, "int64_t")}

HEADER = r"""// Generated by scratch/random_programs.py (plan 1.10), %(tag)s
#include <stdint.h>
#ifdef NATIVE
#include <stdio.h>
#include <stdlib.h>
static uint8_t in_[2];
static int pos_, hit_, probed_;
static uint64_t probe_;
static uint8_t nd_uint8(void) { return in_[pos_++]; }
#define assume(c) do { if (!(c)) return 0; } while (0)
#define sassert(c) do { if (!(c)) hit_ = 1; } while (0)
#define PROBE(e) (probed_ = 1, probe_ = (uint64_t)(e), (e))
#define VASSERT(c) ((void)0)
#define main prog_main
#else
#include "seahorn/seahorn.h"
extern uint8_t nd_uint8(void);
#define PROBE(e) (e)
#define VASSERT(c) __VERIFIER_assert(c)
#endif
"""

DRIVER = r"""
#ifdef NATIVE
#undef main
static uint64_t seen_[65536];
static int cmp_(const void *x, const void *y) {
  uint64_t u = *(const uint64_t *)x, v = *(const uint64_t *)y;
  return u < v ? -1 : u > v;
}
// argv[1]: "check" prints REACHABLE <inputs> or UNREACHABLE; "sample"
// prints E's value for every STRIDE-th input past the assume. Both then
// print "COUNTS <inputs past the assume> <inputs reaching the error, in
// check mode> <distinct values of E>".
int main(int argc, char **argv) {
  int sample = argc > 1 && argv[1][0] == 's', n = 0, hits = 0, found = 0;
  for (int a = 0; a < 256; ++a)
    for (int b = 0; b < %(binputs)d; ++b) {
      in_[0] = (uint8_t)a; in_[1] = (uint8_t)b;
      pos_ = 0; hit_ = 0; probed_ = 0;
      prog_main();
      if (probed_) {
        if (sample && n %% %(stride)d == 0)
          printf("V %%llu\n", (unsigned long long)probe_);
        seen_[n++] = probe_;
      }
      if (!sample && hit_) {
        ++hits;
        if (!found) printf("REACHABLE %%d %%d\n", a, b);
        found = 1;
      }
    }
  int distinct = 0, gaps = 0;
  qsort(seen_, n, sizeof seen_[0], cmp_);
  for (int i = 0; i < n; ++i) distinct += i == 0 || seen_[i] != seen_[i - 1];
  // -- sample mode: up to 64 values just past a value E takes, which E
  // -- never takes (K candidates that are unreachable, yet in E's range)
  for (int i = 0; sample && i < n && gaps < 64; i += 1 + n / 64)
    if (seen_[i] + 1 != 0 && (i + 1 == n || seen_[i + 1] > seen_[i] + 1)) {
      printf("G %%llu\n", (unsigned long long)(seen_[i] + 1));
      ++gaps;
    }
  if (!sample && !found) printf("UNREACHABLE\n");
  printf("COUNTS %%d %%d %%d\n", n, hits, distinct);
  return 0;
}
#endif
"""


class Gen:
    """One random program"""

    def __init__(self, rng, ninputs, arrays):
        self.r = rng
        self.vars = [("a", "u8")] + ([("b", "u8")] if ninputs == 2 else [])
        self.arrays = arrays
        self.in_index = False  # -- an index reads no array (no nesting)
        self.nv = 0

    def const(self, t):
        w = TYPES[t][1]
        k = self.r.choice([0, 1, 2, (1 << w) - 1, 1 << (w - 1), (1 << (w - 1)) - 1,
                           self.r.randrange(1 << w), self.r.randrange(256)])
        k &= (1 << w) - 1
        return f"(({TYPES[t][0]}){k}u{'ll' if w == 64 else ''})"

    def atom(self, t):
        c, _, _ = TYPES[t]
        choices = ["var", "var", "const"] + \
            (["load"] * 2 if self.arrays and not self.in_index else [])
        k = self.r.choice(choices)
        if k == "var":
            v, _ = self.r.choice(self.vars)
            return f"(({c}){v})"
        if k == "const":
            return self.const(t)
        return f"(({c}){self.load()})"

    def index(self, depth):
        self.in_index = True
        idx = self.expr(self.r.choice(list(TYPES)), depth)
        self.in_index = False
        return idx

    def load(self):
        idx = self.index(0)
        k = self.r.choice(["m32", "m8", "bytes"])
        if k == "m32":
            return f"m32[({idx}) & 3]"
        if k == "m8":
            return f"m8[({idx}) & 7]"
        return f"((uint8_t *)m32)[({idx}) & 15]"

    def expr(self, t, d):
        c, w, s = TYPES[t]
        p = "uint64_t" if w == 64 else "uint32_t"
        sp = "int64_t" if w == 64 else "int32_t"
        if d <= 0 or self.r.random() < 0.25:
            return self.atom(t)
        x = lambda: self.expr(t, d - 1)  # noqa: E731
        k = self.r.choice(["arith", "arith", "arith", "div", "sdiv", "shift", "unary",
                           "cast", "ite", "cmp"])
        if k == "arith":
            op = self.r.choice(["+", "-", "*", "&", "|", "^"])
            return f"(({c})(({p})({x()}) {op} ({p})({x()})))"
        if k == "div":
            op = self.r.choice(["/", "%"])
            y = x()
            if self.r.random() < 0.5:
                return f"(({c})(({p})({x()}) {op} (({p})({y}) | 1u)))"
            return f"(({c})(({p})({x()}) {op} ((({p})({y})) ? (({p})({y})) : 1u)))"
        if k == "sdiv":
            op = self.r.choice(["/", "%"])
            # -- signed, divisor positive: no division by 0, no MIN / -1
            mx = "INT64_MAX" if w == 64 else "INT32_MAX"
            return (f"(({c})(({sp})({s})({x()}) {op} ((({sp})({s})({x()}) & {mx}) | 1)))")
        if k == "shift":
            y = f"(({x()}) & {w - 1})"
            op = self.r.choice(["shl", "lshr", "ashr"])
            if op == "shl":
                return f"(({c})(({p})({x()}) << {y}))"
            if op == "lshr":
                return f"(({c})(({p})({x()}) >> {y}))"
            return f"(({c})(({sp})({s})({x()}) >> {y}))"
        if k == "unary":
            op = self.r.choice(["~", "-"])
            return f"(({c})({op}({p})({x()})))"
        if k == "cast":
            t2 = self.r.choice(list(TYPES))
            e2 = self.expr(t2, d - 1)
            if self.r.random() < 0.5:
                return f"(({c})({e2}))"  # -- truncate or zero-extend
            return f"(({c})({TYPES[t2][2]})({e2}))"  # -- sign-extend or truncate
        if k == "ite":
            return f"(({c})(({self.cond(d - 1)}) ? ({x()}) : ({x()})))"
        return f"(({c})({self.cond(d - 1)}))"

    def cond(self, d):
        k = self.r.choice(["ucmp", "ucmp", "scmp", "not", "and", "or"] if d > 0
                          else ["ucmp", "scmp"])
        if k in ("ucmp", "scmp"):
            t = self.r.choice(list(TYPES))
            op = self.r.choice(["==", "!=", "<", "<=", ">", ">="])
            x, y = self.expr(t, d), self.expr(t, d)
            if k == "ucmp":
                return f"(({x}) {op} ({y}))"
            s = TYPES[t][2]
            return f"((({s})({x})) {op} (({s})({y})))"
        if k == "not":
            return f"(!{self.cond(d - 1)})"
        op = "&&" if k == "and" else "||"
        return f"({self.cond(d - 1)} {op} {self.cond(d - 1)})"

    def assign(self, indent):
        """An assignment to an existing variable or an array cell"""
        if self.arrays and self.r.random() < 0.4:
            idx = self.index(1)
            k = self.r.choice(["m32", "m8", "bytes"])
            if k == "m32":
                return f"{indent}m32[({idx}) & 3] = {self.expr('u32', 2)};\n"
            if k == "m8":
                return f"{indent}m8[({idx}) & 7] = {self.expr('u8', 2)};\n"
            return f"{indent}((uint8_t *)m32)[({idx}) & 15] = {self.expr('u8', 2)};\n"
        locals_ = [v for v in self.vars if v[0].startswith("v")]
        if not locals_:
            return self.declare(indent, top=False)
        v, t = self.r.choice(locals_)
        return f"{indent}{v} = {self.expr(t, 2)};\n"

    def declare(self, indent, top=True):
        t = self.r.choice(list(TYPES))
        v = f"v{self.nv}"
        self.nv += 1
        line = f"{indent}{TYPES[t][0]} {v} = {self.expr(t, 2)};\n"
        if top:
            self.vars.append((v, t))
        return line

    def program(self):
        out = ""
        if self.arrays:
            w = [self.r.randrange(1 << 32) for _ in range(4)]
            b = [self.r.randrange(256) for _ in range(8)]
            out += "  uint32_t m32[4] = {" + ", ".join(f"{x}u" for x in w) + "};\n"
            out += "  uint8_t m8[8] = {" + ", ".join(f"{x}u" for x in b) + "};\n"
        nstmt = self.r.randint(3, 7)
        for _ in range(nstmt):
            k = self.r.random()
            if k < 0.45:
                out += self.declare("  ")
            elif k < 0.75 and len(self.vars) > 1:
                out += f"  if ({self.cond(1)}) {{\n"
                for _ in range(self.r.randint(1, 2)):
                    out += self.assign("    ")
                out += "  } else {\n"
                for _ in range(self.r.randint(1, 2)):
                    out += self.assign("    ")
                out += "  }\n"
            else:
                out += self.assign("  ")
        return out


def run(cmd, timeout=None, cwd=None, env=None):
    """(return code or "TIMEOUT", output). The command runs in a process
    group of its own, killed whole on a timeout: `sea` starts seahorn as a
    child, which would otherwise outlive it."""
    p = subprocess.Popen(cmd, env=env or ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, cwd=cwd, start_new_session=True)
    try:
        out, _ = p.communicate(timeout=timeout)
        return p.returncode, check_traces.ANSI.sub("", out)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        out, _ = p.communicate()
        return "TIMEOUT", check_traces.ANSI.sub("", out or "")


def native(src, mode, workdir):
    """Compile src natively with UBSan (no recovery) and run it in mode
    "check" or "sample"; (ok, output)"""
    exe = os.path.join(workdir, os.path.basename(src)[:-2] + "." + mode)
    rc, out = run([os.path.join(LLVM, "clang"), "-DNATIVE", "-O0", "-g", "-w",
                   "-fsanitize=undefined", "-fno-sanitize-recover=undefined",
                   src, "-o", exe])
    if rc != 0:
        return False, "COMPILE: " + out
    rc, out = run([exe, mode], timeout=120)
    if rc != 0 or "runtime error" in out:
        return False, f"RUN ({rc}): " + out[-2000:]
    return True, out


COUNTS = re.compile(r"^COUNTS (\d+) (\d+) (\d+)$", re.M)


def make(i, seed, outdir):
    """Write program i; returns (path, config, truth, witness, counts) or an
    error in place of the truth. counts = {past assume, reach error, distinct
    values of E, attempts, trivial}."""
    r = random.Random(f"{seed}-{i}")
    cfg = {"lambdas": r.random() < 0.35, "opt": r.choice(["-O0", "-O3"]),
           "inputs": r.choice([1, 2]), "arrays": r.random() < 0.55,
           "assume": r.random() < 0.3}
    if VACUITY:
        # -- not drawn: the programs stay those of the same seed without VACUITY
        cfg["inc"] = i % 2 == 1
    reads = "  uint8_t a = nd_uint8();\n" + \
        ("  uint8_t b = nd_uint8();\n" if cfg["inputs"] == 2 else "")
    total = 256 ** cfg["inputs"]
    tag = f"seed {seed}, program {i}: " + ", ".join(f"{k}={v}" for k, v in cfg.items())
    progs = os.path.join(outdir, "progs")
    work = os.path.join(outdir, "native")
    src = os.path.join(progs, f"p{i:04d}.c")
    # -- a program whose E is constant, or whose assume excludes every input,
    # -- says nothing about the solver (review of 2026-11-19): try again, up
    # -- to 8 times, and count the ones that stay trivial
    for attempt in range(8):
        r = random.Random(f"{seed}-{i}-{attempt}")
        g = Gen(r, cfg["inputs"], cfg["arrays"])
        pre = ""
        if cfg["assume"]:
            # -- over the inputs only: it comes before the arrays and locals
            g.arrays = False
            pre = f"  assume({g.cond(0)});\n"
            g.arrays = cfg["arrays"]
        body = g.program()
        t = r.choice(list(TYPES))
        c, w, _ = TYPES[t]
        p = "uint64_t" if w == 64 else "uint32_t"
        # -- E reads a variable of the body (a later one more often), so the
        # -- body's computation reaches the assertion
        locs = [v for v in g.vars if v[0].startswith("v")] or g.vars
        v = locs[min(len(locs) - 1, int(len(locs) * (1 - r.random() ** 2)))][0]
        op = r.choice(["+", "^", "-", "*"])
        e = f"(({c})(({p})({v}) {op} ({p})({g.expr(t, 2)})))"

        def text(k):
            return (HEADER % {"tag": tag} +
                    "\nint main(void) {\n" + reads + pre + body +
                    (f"  VASSERT({e} != (({c}){k}u{'ll' if w == 64 else ''}));\n"
                     if VACUITY else "") +
                    f"  sassert(PROBE({e}) != (({c}){k}u{'ll' if w == 64 else ''}));\n"
                    "  return 0;\n}\n" +
                    DRIVER % {"binputs": 256 if cfg["inputs"] == 2 else 1,
                              "stride": max(1, total // 64)})

        # -- 1. sample E's values with K = 0 (K does not change E)
        open(src, "w").write(text(0))
        ok, out = native(src, "sample", work)
        if not ok:
            return src, cfg, "GEN-UB", out, {}
        cm = COUNTS.search(out)
        passed, distinct = int(cm.group(1)), int(cm.group(3))
        if passed > 0 and distinct >= 2:
            break
    trivial = not (passed > 0 and distinct >= 2)
    values = [int(x) for x in re.findall(r"^V (\d+)$", out, re.M)]
    # -- a value just past one E takes, inside E's type: unreachable, and
    # -- close to E's values (added after the first 2000-program run, whose
    # -- decided runs were 26.7% unreachable, under N2's 30%)
    gaps = [int(x) for x in re.findall(r"^G (\d+)$", out, re.M) if int(x) < (1 << w)]
    roll = r.random()
    if roll < 0.4 and values:
        k = r.choice(values)  # -- reachable
    elif roll < 0.6 and gaps:
        k = r.choice(gaps)  # -- unreachable
    elif roll < 0.85 and values:
        # -- next to a value E takes: often unreachable, and too close for
        # -- the front end's range reasoning to discharge
        k = (r.choice(values) + r.choice([1, -1, 2, 3, 0x80, 0x100])) % (1 << w)
    else:
        k = int(g.const(t).split(")")[1].rstrip("ul"))
    # -- 2. the program itself, and its truth from running it on every input
    open(src, "w").write(text(k))
    ok, out = native(src, "check", work)
    if not ok:
        return src, cfg, "GEN-UB", out, {}
    m = re.search(r"^(REACHABLE \d+ \d+|UNREACHABLE)$", out, re.M)
    cm = COUNTS.search(out)
    if not m or not cm:
        return src, cfg, "ORACLE-ERROR", out, {}
    truth = "sat" if m.group(1).startswith("REACHABLE") else "unsat"
    counts = {"passed": int(cm.group(1)), "hits": int(cm.group(2)),
              "distinct": int(cm.group(3)), "attempts": attempt + 1, "trivial": trivial}
    # -- the oracle agrees with itself: a sampled K reaches the error, and
    # -- the error is reachable exactly when some input hits it
    if ((k in values and truth != "sat") or (k in gaps and truth != "unsat")
            or ((counts["hits"] > 0) != (truth == "sat"))):
        return src, cfg, "ORACLE-ERROR", f"K={k}: {out.strip()[-300:]}", {}
    return src, cfg, truth, m.group(1), counts


def trace_nd_values(out):
    """"all nondet" if the trace has nd_uint8() calls and each shows
    nondet() as its value; "values" if some shows a value; "no calls" """
    m = re.search(r"^Begin trace\s*$(.*?)^End trace\s*$", out, re.S | re.M)
    lines = m.group(1).splitlines() if m else []
    shown = []
    for i, line in enumerate(lines):
        c = re.match(r"^\s*%(\S+) = (?:tail )?call (?:\w+ )*i\d+ @nd_\w+\(\)", line)
        if c and i + 1 < len(lines):
            v = re.match(r"^\s*%" + re.escape(c.group(1)) + r" (.*)$", lines[i + 1])
            shown.append(v.group(1).strip() if v else "")
    if not shown:
        return "no calls"
    return "all nondet" if all(s == "nondet()" for s in shown) else "values"


def solve(src, cfg, solver, outdir):
    """One sea run (+ harness run); a dict of results"""
    name = os.path.basename(src)[:-2]
    runs = os.path.join(outdir, "runs")
    harness = os.path.join(runs, f"{name}.{solver}.ll")
    enc = os.path.join(runs, f"{name}.{solver}.enc")
    for f in (harness, enc):
        if os.path.exists(f):
            os.remove(f)
    cmd = ["sea", "bpf", "-m64", cfg["opt"], "--bmc=opsem",
           f"--horn-bmc-solver={solver}"]
    logs = BW_LOGS if solver == "smt-bw" else []
    if not VACUITY:
        cmd += [":".join(["--log=cex"] + logs), f"--cex={harness}"]
    elif logs:
        cmd.append("--log=" + ":".join(logs))
    if cfg["lambdas"]:
        cmd.append("--horn-bv2-lambdas")
    if VACUITY:
        cmd.append("--horn-bv2-vacuity-check=all")
        if cfg["inc"]:
            cmd.append("--horn-bv2-vacuity-check-inc")
        if solver == "smt-bw":
            cmd.append("--horn-bv2-vacuity-solver=smt-bw")
    if solver == "smt-bw" and CHECK:
        cmd.append(f"--horn-bw-check-encoding={enc}")
    if solver == "smt-bw":
        cmd += BW_OPTS
    with tempfile.TemporaryDirectory() as tmp:
        rc, out = run(cmd + [src], timeout=TIMEOUT, cwd=tmp)
    open(os.path.join(runs, f"{name}.{solver}.log"), "w").write(out)
    answer = "timeout" if rc == "TIMEOUT" else \
        (re.findall(r"^(sat|unsat|unknown)$", out, re.M) or ["none"])[-1]
    # -- SeaHorn's front end proved the assertion before any solver ran
    if answer == "none" and rc == 0 and "no assertion was found" in out:
        answer = "discharged"
    res = {"answer": answer, "rc": rc, "blocks": None, "reached": "",
           "enc": {}, "no_values": False,
           "ran": False,
           "ill_sorted": bool((Z3_ILL_SORTED if solver == "smt-z3" else BW_ILL_SORTED).search(out)),
           "reports": [" ".join(m[:2]) + f" ({m[2]})" for m in REPORT.findall(out)],
           "sites": REPORT_SITE.findall(out)}
    if answer == "sat" and not VACUITY:
        blocks, _, _ = check_traces.trace_of(out)
        res["blocks"] = blocks
        # -- a trace whose every nd_uint8() call shows nondet() (plan 1.7's
        # -- case, gone since 3.6; counted when it fails to reach the error).
        # -- (check_traces.trace_of's values miss these calls: they read
        # -- `call zeroext i8 @nd_uint8()`.)
        res["no_values"] = trace_nd_values(out) == "all nondet"
        if os.path.exists(harness):
            # -- an executable of its own: without -o, sea cex writes
            # -- /tmp/<name>_debug.exe, shared by both solvers' runs
            exe = os.path.join(runs, f"{name}.{solver}.exe")
            if os.path.exists(exe):
                os.remove(exe)
            with tempfile.TemporaryDirectory() as tmp:
                rrc, rout = run(["sea", "cex", "-m64", "--run", "-g", "-o", exe,
                                 src, harness], timeout=TIMEOUT, cwd=tmp, env=CEX_ENV)
            open(os.path.join(runs, f"{name}.{solver}.run.log"), "w").write(rout)
            res["ran"] = RAN in rout
            res["reached"] = "yes" if RAN in rout and REACHED in rout else "no"
        else:
            res["reached"] = "no harness"
    if os.path.exists(enc):
        for line in open(enc):
            v = line.split("\t", 1)[0].strip()
            if v:
                res["enc"][v] = res["enc"].get(v, 0) + 1
    return res


def multi_site_verdict(reports, sites, truth, passed, answer):
    """(verdict, rule) of a VACUITY run whose lines name several sites
    (module docstring, "Several assertion sites")"""
    rule = ["several sites: some assertion failed (sat) iff truth sat; "
            "some vacuity passed (sat) iff an input passes the assume"]
    lines = list(zip(sites, reports))
    for i, (site, r) in enumerate(lines):
        nxt = lines[i + 1] if i + 1 < len(lines) else None
        if r.startswith("assertion"):
            # -- an assertion line follows its own site's vacuity pass
            if i == 0 or lines[i - 1] != (site, "vacuity passed (sat)"):
                return "VAC-WRONG", rule
        elif r == "vacuity passed (sat)":
            if not (nxt and nxt[0] == site and nxt[1].startswith("assertion")) \
                    and not (answer == "timeout" and nxt is None):
                return "VAC-WRONG", rule
    asr = [r for r in reports if r.startswith("assertion")]
    vac = [r for r in reports if r.startswith("vacuity")]
    # -- a decided line against the truth is wrong, unknowns or not
    if truth == "unsat" and "assertion failed (sat)" in asr:
        return "VAC-WRONG", rule
    if passed == 0 and "vacuity passed (sat)" in vac:
        return "VAC-WRONG", rule
    unknown = answer == "timeout" or any(r.endswith("(unknown)") for r in reports)
    missing = (truth == "sat" and "assertion failed (sat)" not in asr) or \
              (passed > 0 and "vacuity passed (sat)" not in vac)
    if missing:
        return ("VAC-UNKNOWN" if unknown else "VAC-WRONG"), rule
    return ("VAC-UNKNOWN" if unknown else "VAC-MULTI-OK"), rule


def vacuity_verdict(reports, truth, passed, answer, seahorn_bug, sites=None):
    """(verdict, expected report lines) of one VACUITY run (module docstring)"""
    if sites and len(sites) == len(reports) and len(set(sites)) > 1 and not seahorn_bug:
        return multi_site_verdict(reports, sites, truth, passed, answer)
    if passed > 0:
        want = ["vacuity passed (sat)",
                "assertion passed (unsat)" if truth == "unsat" else "assertion failed (sat)"]
    else:
        want = ["vacuity failed (unsat)"]
    if reports == want:
        return "VAC-OK", want
    if seahorn_bug:
        return "VAC-SEAHORN-BUG", want
    # -- decided lines as expected up to an unknown, which ends the checks
    # -- (a vacuity unknown skips the assertion check)
    for j, line in enumerate(reports):
        if line.endswith("(unknown)"):
            ok = (reports[:j] == want[:j] and j == len(reports) - 1 and j < len(want)
                  and line.split()[0] == want[j].split()[0]
                  and (line.startswith("assertion") or j == 0))
            return ("VAC-UNKNOWN" if ok else "VAC-WRONG"), want
    # -- a run that timed out stops anywhere, but must not say anything wrong
    if answer == "timeout" and reports == want[:len(reports)]:
        return "VAC-UNKNOWN", want
    if not reports and answer == "discharged":
        return "VAC-NONE", want
    return "VAC-WRONG", want


def self_test(outdir):
    """N5, first half: the oracle on two hand-written programs"""
    progs = os.path.join(outdir, "progs")
    work = os.path.join(outdir, "native")
    # -- 3a = 9 (mod 256) only for a = 3; 2a is never 7. Both E are one-to-one.
    cases = {"reach": ("uint8_t a = nd_uint8();\n  sassert(PROBE((uint8_t)(a * 3u)) != 9u);\n",
                       "REACHABLE 3 0\nCOUNTS 256 1 256"),
             "unreach": ("uint8_t a = nd_uint8();\n  sassert(PROBE((uint32_t)a * 2u) != 7u);\n",
                         "UNREACHABLE\nCOUNTS 256 0 256")}
    bad = []
    for name, (body, want) in cases.items():
        src = os.path.join(progs, f"selftest-{name}.c")
        open(src, "w").write(HEADER % {"tag": "self test"} + "\nint main(void) {\n  " +
                             body + "  return 0;\n}\n" +
                             DRIVER % {"binputs": 1, "stride": 1})
        ok, out = native(src, "check", work)
        if not ok or want not in out:
            bad.append(f"{name}: wanted {want}, got {out.strip()[:200]}")
    return bad


def main():
    n, seed, outdir = int(sys.argv[1]), sys.argv[2], sys.argv[3]
    for d in ("progs", "runs", "native"):
        os.makedirs(os.path.join(outdir, d), exist_ok=True)
    problems = self_test(outdir)
    for p in problems:
        print("SELF-TEST FAIL", p)

    with concurrent.futures.ThreadPoolExecutor(JOBS) as ex:
        made = list(ex.map(lambda i: make(i, seed, outdir), range(n)))
        jobs = {}
        for src, cfg, truth, wit, _ in made:
            if truth in ("sat", "unsat"):
                for s in SOLVERS:
                    jobs[(src, s)] = ex.submit(solve, src, cfg, s, outdir)
        results = {k: f.result() for k, f in jobs.items()}

    counts = {}
    notes = []

    def count(key, k=1):
        counts[key] = counts.get(key, 0) + k

    rows = ["program\tconfig\ttruth\tinputs-past-assume\tinputs-hitting\tdistinct-E"
            "\ttrivial\tsolver\tanswer\tverdict\tharness\tencoding"]
    for src, cfg, truth, wit, pc in made:
        name = os.path.basename(src)[:-2]
        conf = ",".join(f"{k}={v}" for k, v in cfg.items())
        if truth not in ("sat", "unsat"):
            count(truth)
            problems.append(f"{name}: {truth}: {wit.strip()[:300]}")
            rows.append(f"{name}\t{conf}\t{truth}\t-\t-\t-\t-\t-\t-\t{truth}\t-\t-")
            continue
        count("programs")
        count(f"truth {truth}")
        count("trivial programs (kept after 8 attempts)" if pc["trivial"] else
              "input-dependent programs")
        for s in SOLVERS:
            res = results[(src, s)]
            a = res["answer"]
            count(f"{s} runs")
            if a == truth:
                verdict = "OK"
            elif a == "discharged":
                # -- no solver ran; right only if the error is unreachable
                verdict = "FRONTEND-OK" if truth == "unsat" else "FRONTEND-WRONG"
                if truth != "unsat":
                    problems.append(f"{name} {s}: front end discharged a reachable error")
            elif a in ("unknown", "timeout"):
                verdict = "UNKNOWN"
                if a == "timeout":
                    count(f"{s} UNKNOWN (timeout)")
            elif a in ("sat", "unsat"):
                verdict = "WRONG"
                problems.append(f"{name} {s}: answered {a}, truth {truth} ({wit})")
            elif (s == "smt-z3" and res["ill_sorted"] and "smt-bw" in SOLVERS
                  and results[(src, "smt-bw")]["ill_sorted"]
                  and results[(src, "smt-bw")]["answer"] == "unknown"):
                # -- the known SeaHorn bug (module docstring): recorded, not a failure
                verdict = "SEAHORN-BUG"
                notes.append(f"{name}: SeaHorn's icmp-on-i1 bug: smt-z3 crashed "
                             f"(rc {res['rc']}), smt-bw answered unknown")
            else:
                verdict = "ERROR"
                problems.append(f"{name} {s}: no answer (rc {res['rc']})")
            count(f"{s} {verdict}")
            # -- an answer, then a crash (sea exits 0 after sat, unsat, unknown)
            if s == "smt-bw" and a in ("sat", "unsat", "unknown") and res["rc"] != 0:
                problems.append(f"{name} {s}: answered {a}, then exited with rc {res['rc']}")
            # -- N2, over the runs where the solver decided an input-dependent
            # -- program (not discharged by the front end, not unknown)
            if a in ("sat", "unsat") and not pc["trivial"]:
                count(f"{s} decided runs")
                count(f"{s} decided runs, truth {truth}")
                if truth == "sat" and pc["hits"] < pc["passed"]:
                    count(f"{s} decided runs, truth sat, not every input hits")
                count(f"{s} decided runs, " + ("lambdas" if cfg["lambdas"] else "default memory"))
                count(f"{s} decided runs, opt {cfg['opt']}")
                count(f"{s} decided runs, " + ("arrays" if cfg["arrays"] else "no arrays"))
            harness = res["reached"]
            if a == "sat" and not VACUITY:
                count(f"{s} sat harnesses")
                if res["reached"] == "yes":
                    count(f"{s} harness reached")
                else:
                    if res["no_values"]:
                        count(f"{s} harness NOT reached, trace without values")
                    count(f"{s} harness NOT reached")
                    problems.append(f"{name} {s}: harness: {res['reached']}")
            # -- N4: the formula check ran, and found every formula SAME
            for v, c in res["enc"].items():
                count(f"{s} formulas {v}", c)
                if v in ("DIFFERENT", "UNCHECKED") or (v == "UNDECIDED" and not cfg["lambdas"]):
                    problems.append(f"{name} {s}: formula check {v}")
            if (CHECK and s == "smt-bw" and a in ("sat", "unsat", "unknown")
                    and not res["enc"]):
                problems.append(f"{name} {s}: answered {a}, yet no formula was checked")
            if VACUITY:
                vv, want = vacuity_verdict(res["reports"], truth, pc["passed"], a,
                                           verdict == "SEAHORN-BUG", res["sites"])
                count(f"{s} {vv}")
                count(f"{s} report lines", len(res["reports"]))
                count(f"{s} {'incremental' if cfg['inc'] else 'non-incremental'} {vv}")
                if vv == "VAC-WRONG":
                    problems.append(f"{name} {s}: vacuity reports {res['reports']}, "
                                    f"expected {want}")
                elif vv == "VAC-MULTI-OK":
                    notes.append(f"{name} {s}: several assertion sites, judged per "
                                 f"program: {res['reports']}")
                elif vv == "VAC-NONE":
                    notes.append(f"{name} {s}: no vacuity check ran (the front end "
                                 f"discharged the program)")
                harness += f" [{vv}]"
            enc = ",".join(f"{v}:{c}" for v, c in sorted(res["enc"].items()))
            rows.append(f"{name}\t{conf}\t{truth}\t{pc['passed']}\t{pc['hits']}\t"
                        f"{pc['distinct']}\t{pc['trivial']}\t{s}\t{a}\t{verdict}\t"
                        f"{harness}\t{enc}")
        # -- VACUITY: where both solvers decided every check, their lines are
        # -- equal, site by site (module docstring; for one site, VAC-OK
        # -- already implies it)
        if len(SOLVERS) == 2 and VACUITY:
            r0, r1 = results[(src, SOLVERS[0])], results[(src, SOLVERS[1])]
            dec = [r["answer"] != "timeout" and r["reports"]
                   and not any(x.endswith("(unknown)") for x in r["reports"]) for r in (r0, r1)]
            if all(dec):
                count("both solvers decided every check")
                if list(zip(r0["sites"], r0["reports"])) != list(zip(r1["sites"], r1["reports"])):
                    problems.append(f"{name}: the solvers' report lines differ: "
                                    f"{r0['reports']} vs {r1['reports']}")
        # -- T1: traces of the two solvers, where both answered sat
        if len(SOLVERS) == 2 and not VACUITY:
            r0, r1 = results[(src, SOLVERS[0])], results[(src, SOLVERS[1])]
            if r0["answer"] == r1["answer"] == "sat":
                count("both sat")
                if r0["blocks"] is not None and r0["blocks"] == r1["blocks"]:
                    count("traces same blocks")
                else:
                    count("traces different blocks")
                    if r0["reached"] == r1["reached"] == "yes":
                        count("traces different blocks, both harnesses reach the error")
                    else:
                        count("traces different blocks, a harness does not reach the error")
    # -- each excuse is bounded (module docstring)
    def over(key, total_key, pct, what):
        k, n = counts.get(key, 0), counts.get(total_key, 0)
        if n and 100.0 * k / n > pct:
            problems.append(f"ALL {what}: {k} of {n} (more than {pct:g}%)")
    over("smt-z3 SEAHORN-BUG", "programs", KNOWN_BUG_MAX_PCT,
         "smt-z3 crashes put down to the known SeaHorn bug")
    if VACUITY:
        over("smt-bw VAC-UNKNOWN", "smt-bw runs", UNKNOWN_MAX_PCT,
             "smt-bw vacuity/assertion checks unknown")
        for s in SOLVERS:
            if not counts.get(f"{s} VAC-OK"):
                problems.append(f"ALL {s}: no run with the expected report lines")
    # -- giving up everywhere is safe, but must not pass (module docstring)
    for s in SOLVERS:
        if s != "smt-bw" or not counts.get(f"{s} runs"):
            continue
        u, n = counts.get(f"{s} UNKNOWN", 0), counts[f"{s} runs"]
        if 100.0 * u / n > UNKNOWN_MAX_PCT:
            problems.append(f"ALL {s}: unknown on {u} of {n} runs "
                            f"(more than {UNKNOWN_MAX_PCT:g}%)")
    open(os.path.join(outdir, "results.tsv"), "w").write("\n".join(rows) + "\n")
    for k in sorted(counts):
        print(f"{k}: {counts[k]}")
    for nt in notes:
        print("NOTE", nt)
    for p in problems:
        print("PROBLEM", p)
    print("RANDOM PROGRAMS", "PASS" if not problems else f"FAIL ({len(problems)} problems)")
    return 1 if problems else 0

if __name__ == "__main__":
    sys.exit(main())
