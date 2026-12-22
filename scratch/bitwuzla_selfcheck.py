#!/usr/bin/env python3
"""Plan 1.10, criterion B1: Bitwuzla's own check of its models and cores.

Replays every .smt2 file under the given folders in the standalone
bitwuzla twice (DBG_CHECK_MODEL / DBG_CHECK_UNSAT_CORE of plan 1.10 item 2;
in 0.9.1 these are ordinary options whose default is "debug build",
option.cpp:549-558). A failed check prints an error
(solving_context.cpp:272-292).
  - model run, --check-model: after sat, Bitwuzla checks its model;
  - core run, --check-unsat-core --produce-unsat-cores: after unsat, its
    core. --check-unsat-core alone checks nothing: cores must be produced
    (check_unsat_core.cpp:25-28). The two are separate runs because
    producing cores changes Bitwuzla's preprocessing (plan 1.8), which
    turns some answers (constant-array equalities) into unknown.

Counts per run: sat/unsat (checked), unknown, timeout, and FAILED (an
error, a crash, or no answer). Controls run first:
  - the 1.6 formula `q = (all7 = c7)` over 2-bit indices, on which Bitwuzla
    0.9.1's model is wrong (q = false): the model run must FAIL on it;
  - a small unsat formula at log level 2: the core run must log
    "check unsat core" (no input with a wrong core is known, so this shows
    the check runs, not that it can fail).

Usage: python3 -I scratch/bitwuzla_selfcheck.py DIR [DIR ...]
Environment: BITWUZLA_BIN, JOBS (default 8), LIMIT_S (default 60).
Prints SELFCHECK lines; exits 1 if a file fails or the control passes.
"""
import concurrent.futures
import os
import subprocess
import sys
import tempfile

BITWUZLA = os.environ.get("BITWUZLA_BIN",
                          os.path.expanduser("~/opt/bitwuzla-0.9.1/bin/bitwuzla"))
JOBS = int(os.environ.get("JOBS", "8"))
LIMIT_S = int(os.environ.get("LIMIT_S", "60"))
RUNS = {"model": ["--check-model"],
        "core": ["--check-unsat-core", "--produce-unsat-cores"]}
NO_FORMULA = "; Bitwuzla adapter: no formula written"

# -- 2-bit indices: all7 writes 7 at every index over const(3), so it equals
# -- const(7) and q must be true; Bitwuzla 0.9.1's model says false
CONTROL = """(set-logic QF_ABV)
(declare-const q Bool)
(define-fun all7 () (Array (_ BitVec 2) (_ BitVec 8))
  (store (store (store (store ((as const (Array (_ BitVec 2) (_ BitVec 8))) #x03)
    #b00 #x07) #b01 #x07) #b10 #x07) #b11 #x07))
(define-fun c7 () (Array (_ BitVec 2) (_ BitVec 8)) ((as const (Array (_ BitVec 2) (_ BitVec 8))) #x07))
(assert (= q (= all7 c7)))
(check-sat)
"""
CORE_CONTROL = """(set-logic QF_BV)
(declare-const x (_ BitVec 8))
(assert (= (bvadd x #x01) #x00))
(assert (= x #x05))
(check-sat)
"""


def replay(path, run, extra=()):
    """(verdict, detail): sat, unsat, unknown, timeout, FAILED"""
    try:
        p = subprocess.run([BITWUZLA, "-t", str(LIMIT_S * 1000), *RUNS[run], *extra, path],
                           capture_output=True, text=True, timeout=LIMIT_S * 3)
    except subprocess.TimeoutExpired:
        return "timeout", ""
    text = p.stdout + p.stderr
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    if any("error" in l.lower() or "failed" in l.lower() for l in lines):
        return "FAILED", " ".join(lines)[:200]
    answers = [l for l in lines if l in ("sat", "unsat", "unknown")]
    if p.returncode != 0 or not answers:
        return "FAILED", f"rc {p.returncode}: " + " ".join(lines)[:200]
    return answers[-1], ""


def main():
    with tempfile.TemporaryDirectory() as d:
        ctl = os.path.join(d, "control.smt2")
        open(ctl, "w").write(CONTROL)
        cv, cd = replay(ctl, "model")
        cctl = os.path.join(d, "core-control.smt2")
        open(cctl, "w").write(CORE_CONTROL)
        p = subprocess.run([BITWUZLA, "-l", "2", *RUNS["core"], cctl],
                           capture_output=True, text=True, timeout=60)
        core_ran = "check unsat core" in p.stdout + p.stderr
    control_ok = cv == "FAILED" and "model check failed" in cd and core_ran
    print(f"SELFCHECK controls: wrong 1.6 model -> {cv} ({cd}); "
          f"core check runs: {'yes' if core_ran else 'NO'}")

    files, skipped = [], 0
    for top in sys.argv[1:]:
        for root, _, names in os.walk(top):
            for n in names:
                if n.endswith(".smt2"):
                    p = os.path.join(root, n)
                    with open(p) as f:
                        head = f.read(len(NO_FORMULA))
                    # -- no formula: an assertion not encoded, or an empty
                    # -- file (no solver ran: every assertion discharged)
                    if head == NO_FORMULA or not head.strip():
                        skipped += 1
                        continue
                    files.append(p)
    files.sort()
    print(f"SELFCHECK skipped {skipped} files with no formula (empty, or an assertion not encoded)")
    failed = 0
    for run in RUNS:
        with concurrent.futures.ThreadPoolExecutor(JOBS) as ex:
            results = list(ex.map(lambda f: replay(f, run), files))
        counts = {}
        for f, (v, detail) in zip(files, results):
            counts[v] = counts.get(v, 0) + 1
            if v == "FAILED":
                print(f"SELFCHECK FAILED ({run} run) {f}: {detail}")
        failed += counts.get("FAILED", 0)
        print(f"SELFCHECK {run} run: {len(files)} files; " +
              ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    ok = control_ok and not failed and files
    print("SELFCHECK " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1

if __name__ == "__main__":
    sys.exit(main())
