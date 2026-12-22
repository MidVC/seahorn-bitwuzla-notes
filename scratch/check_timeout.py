#!/usr/bin/env python3
"""Plan 2.2: --horn-bmc-solver-timeout end to end (the verify_all row timeout).

  programs: scratch/timeout/factor.c and factor_lambda.c, with smt-z3 and
     smt-bw and a 5 s limit: the last answer is unknown, within 10 s of wall
     time, after at least 4.8 s of solving (--horn-stats' BMC.solve). With smt-bw in lambda mode, --log=bitwuzla
     must show that the formula has a quantifier and that the child process
     ran out (the path Bitwuzla's own limit cannot stop).
  control: factor.c with smt-bw and no limit is still running after 30 s,
     so the unknowns above come from the limit.
  p0046: scratch/timeout/p0046.c (plan 1.10's random program that took
     Bitwuzla 4261 s), smt-bw, a 10 s limit: unknown within 30 s.
  one-second: factor.c with smt-bw and a 1 s limit: unknown, after at least
     0.8 s of solving.
  path: path BMC warns that the option is not its own when given it, and
     not otherwise (no Clam needed: it says it is unavailable, then answers).
  (No program run with smt-z3 or smt-bw may warn that the solver cannot
  limit its checks.)
  direct: the direct z3 engine warns that it ignores the option (on
     scratch/mwe/inc.c, which it answers quickly).
  opsem: opsem/opsem2 with --horn-bmc-solver-timeout=60 and both solvers:
     every RUN line gives the same answer as without a limit
     (compare_answers.py: only SAME and NO-ANSWER), and the option is in
     every solving command.

Usage: python3 -I scratch/check_timeout.py OUTDIR [NOLIMIT_DIR]
  NOLIMIT_DIR holds answers-{opsem,opsem2}-{smt-z3,smt-bw}.txt from
  rerun_lit_tests.py without a limit (verify_all's lit/); without it they
  are computed in OUTDIR/nolimit.
QUICK=1 runs only the programs and the direct-engine warning (for
mutate_bitwuzla.py's MUTATE_MODE=timeout).
Prints TIMEOUT lines and TIMEOUT PASS or FAIL; exits 1 on FAIL.
"""
import os
import re
import signal
import subprocess
import sys
import tempfile
import time

URA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(URA, "scratch")
TDIR = os.path.join(S, "timeout")
BUILDS = os.environ.get("SEAHORN_BUILDS", os.path.expanduser("~/builds/seahorn"))
BIN = os.path.join(BUILDS, "build", "run", "bin")
ENV = dict(os.environ, PATH=BIN + ":/opt/homebrew/opt/llvm@18/bin:" + os.environ["PATH"])
TEST = os.path.join(BUILDS, "build", "run", "share", "seahorn", "test")


def flags_of(src):
    for line in open(src):
        if line.startswith("// Flags:"):
            return line[len("// Flags:"):].split()
    return []


def sea(args, src, kill_after):
    """(answer, seconds, output); answer 'running' if killed after kill_after s.
    sea runs in a process group of its own, all killed on a timeout (killing
    sea alone left its seahorn running: review of plan 2.2)"""
    t0 = time.time()
    with tempfile.TemporaryDirectory() as d:
        p = subprocess.Popen(["sea", "bpf", "-m64", "--bmc=opsem", *args, src],
                             cwd=d, env=ENV, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True,
                             start_new_session=True)
        try:
            out, _ = p.communicate(timeout=kill_after)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.communicate()
            return "running", time.time() - t0, ""
    ans = (re.findall(r"^(sat|unsat|unknown)$", out, re.M) or ["none"])[-1]
    return ans, time.time() - t0, out


def solve_secs(out):
    """seahorn's own time for the BMC check (--horn-stats), or -1"""
    m = re.search(r"^BRUNCH_STAT BMC\.solve ([0-9.]+)$", out, re.M)
    return float(m.group(1)) if m else -1.0


def main():
    out_dir = sys.argv[1]
    nolimit = sys.argv[2] if len(sys.argv) > 2 else None
    os.makedirs(out_dir, exist_ok=True)
    ok = True

    def report(name, good, detail):
        nonlocal ok
        ok &= good
        print(f"TIMEOUT {name}: {'OK' if good else 'FAIL'}: {detail}", flush=True)

    # -- programs: a 5 s limit
    for prog in ("factor.c", "factor_lambda.c"):
        src = os.path.join(TDIR, prog)
        for solver in ("smt-z3", "smt-bw"):
            args = [*flags_of(src), f"--horn-bmc-solver={solver}",
                    "--horn-bmc-solver-timeout=5", "--horn-stats"]
            if solver == "smt-bw":
                args.append("--log=bitwuzla")
            ans, secs, text = sea(args, src, 60)
            open(os.path.join(out_dir, f"{prog[:-2]}.{solver}.log"), "w").write(text)
            # -- the solver's own time shows the limit (not the front end, or
            # -- a limit in the wrong unit) ended it
            # -- (BMC.solve is CPU time: when a child process checks, seahorn
            # -- waits, so there the child's log line and the wall time count)
            solve = solve_secs(text)
            # -- Z3 and Bitwuzla can limit their checks: no warning that they cannot
            spurious = "cannot limit its checks" in text
            good = ans == "unknown" and 4.8 <= solve and secs <= 10 and not spurious
            detail = (f"{prog} {solver}: {ans} after {secs:.1f} s (solving {solve:.1f} s)"
                      f"{'; a cannot-limit warning' if spurious else ''}")
            if solver == "smt-bw" and "lambda" in prog:
                quant = "has a quantifier" in text
                ran_out = "a check with a quantifier ran out of time" in text
                good = ans == "unknown" and 5 <= secs <= 10 and quant and ran_out
                detail += (f"; quantifier {'seen' if quant else 'NOT seen'}, child "
                           f"{'ran out' if ran_out else 'did NOT run out'}")
            report("program", good, detail)

    quick = os.environ.get("QUICK") == "1"

    # -- a limit of 1 s (the smallest the option gives)
    ans, secs, text = sea(["--horn-bmc-solver=smt-bw", "--horn-bmc-solver-timeout=1",
                           "--horn-stats"], os.path.join(TDIR, "factor.c"), 60)
    solve = solve_secs(text)
    report("one-second", ans == "unknown" and 0.8 <= solve and secs <= 6,
           f"factor.c smt-bw, 1 s limit: {ans} after {secs:.1f} s (solving {solve:.1f} s)")

    # -- path BMC warns that the option is not its own, only when given it
    # -- (without Clam it only says it is not available, then answers unknown)
    inc = os.path.join(S, "mwe", "inc.c")
    _, _, with_opt = sea(["--horn-bmc-engine=path", "--horn-bmc-solver=smt-z3",
                          "--horn-bmc-solver-timeout=5"], inc, 60)
    _, _, without = sea(["--horn-bmc-engine=path", "--horn-bmc-solver=smt-z3"], inc, 60)
    w1 = "path BMC uses --horn-bmc-path-timeout" in with_opt
    w0 = "path BMC uses --horn-bmc-path-timeout" in without
    report("path", w1 and not w0,
           f"path BMC: warning with the option {'printed' if w1 else 'NOT printed'}, "
           f"without it {'printed' if w0 else 'not printed'}")

    # -- the direct z3 engine ignores the option, and says so (on a quick
    # -- example: a run that is killed loses its output)
    ans, secs, text = sea(["--horn-bmc-solver-timeout=5"],
                          os.path.join(S, "mwe", "inc.c"), 60)
    warned = "ignored by the direct z3 engine" in text
    report("direct", warned,
           f"direct z3 engine: warning {'printed' if warned else 'NOT printed'} ({ans})")
    if quick:
        print(f"TIMEOUT {'PASS' if ok else 'FAIL'} (quick)")
        return 0 if ok else 1

    # -- control: without a limit, factor.c is still running after 30 s
    ans, secs, _ = sea(["--horn-bmc-solver=smt-bw"], os.path.join(TDIR, "factor.c"), 30)
    report("control", ans == "running",
           f"factor.c smt-bw without a limit: {ans} after {secs:.1f} s")

    # -- p0046 with a 10 s limit
    ans, secs, text = sea(["-O0", "--horn-bmc-solver=smt-bw", "--horn-bmc-solver-timeout=10",
                           "--horn-stats"], os.path.join(TDIR, "p0046.c"), 120)
    open(os.path.join(out_dir, "p0046.smt-bw.log"), "w").write(text)
    solve = solve_secs(text)
    report("p0046", ans == "unknown" and 9.8 <= solve and secs <= 30,
           f"smt-bw, 10 s limit: {ans} after {secs:.1f} s (solving {solve:.1f} s)")

    # -- opsem/opsem2 with a generous limit: the same answers
    lim = os.path.join(out_dir, "limit")
    os.makedirs(lim, exist_ok=True)
    env = dict(ENV, OUT=lim, EXTRA_OPTS="--horn-bmc-solver-timeout=60", TAG_SUFFIX="")
    subprocess.run(["bash", os.path.join(S, "run_baseline_0.2.sh"), "smt-z3", "smt-bw"],
                   env=env, stdout=open(os.path.join(lim, "lit.log"), "w"),
                   stderr=subprocess.STDOUT)
    if not nolimit:
        nolimit = os.path.join(out_dir, "nolimit")
        os.makedirs(nolimit, exist_ok=True)
        env = dict(ENV, OUT=nolimit, TAG_SUFFIX="")
        env.pop("EXTRA_OPTS", None)
        subprocess.run(["bash", os.path.join(S, "run_baseline_0.2.sh"), "smt-z3", "smt-bw"],
                       env=env, stdout=open(os.path.join(nolimit, "lit.log"), "w"),
                       stderr=subprocess.STDOUT)
        rerun_into = [nolimit, lim]
    else:
        rerun_into = [lim]
    for d in rerun_into:
        for s in ("smt-z3", "smt-bw"):
            for suite, tdir in (("opsem", os.path.join(TEST, "opsem")),
                                ("opsem2", os.path.join(d, "opsem2-patched"))):
                with open(os.path.join(d, f"answers-{suite}-{s}.txt"), "w") as f:
                    subprocess.run(["python3", "-I", os.path.join(S, "rerun_lit_tests.py"),
                                    os.path.join(d, f"{suite}-{s}.log"), tdir,
                                    "PASS|FAIL|XFAIL|XPASS"],
                                   env=ENV, stdout=f, stderr=subprocess.STDOUT)
    for suite in ("opsem", "opsem2"):
        for s in ("smt-z3", "smt-bw"):
            a = os.path.join(nolimit, f"answers-{suite}-{s}.txt")
            b = os.path.join(lim, f"answers-{suite}-{s}.txt")
            cmp = subprocess.run(["python3", "-I", os.path.join(S, "compare_answers.py"), a, b],
                                 capture_output=True, text=True).stdout
            open(os.path.join(lim, f"compare-{suite}-{s}.txt"), "w").write(cmp)
            last = re.search(r"^all RUN lines: (\{.*\})$", cmp, re.M)
            counts = dict((k, int(n)) for k, n in re.findall(r"'([A-Z-]+)': (\d+)", last.group(1))) if last else {}
            # -- the option reached every solving command of the lit run
            log = open(os.path.join(lim, f"{suite}-{s}.log"), errors="replace").read()
            cmds = [c for c in re.findall(r"^# executed command: (.*)$", log, re.M)
                    if re.search(r"/(seahorn|sea) ", c) and f"--horn-bmc-solver={s}" in c]
            with_opt = [c for c in cmds if "--horn-bmc-solver-timeout=60" in c]
            good = (bool(counts) and counts.get("SAME", 0) > 0
                    and set(counts) <= {"SAME", "NO-ANSWER"}
                    and cmds and len(with_opt) == len(cmds))
            report("opsem", good, f"{suite} {s}, limit 60 s vs none: {counts or 'no comparison'}; "
                                  f"option in {len(with_opt)} of {len(cmds)} solving commands")

    print(f"TIMEOUT {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
