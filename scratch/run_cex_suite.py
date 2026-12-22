#!/usr/bin/env python3
"""Plan step 1.5: SeaHorn's test/cex suite with smt-z3 and with smt-bw.

Each test/cex test writes a harness with `sea fpf --cex=/tmp/NAME.ll`, then
runs it with `sea cex --run` and expects "__VERIFIER_error was executed".
The harness file is fixed, so a stale one left by an earlier run could make
a test pass although this run wrote none. This script therefore deletes
every harness file named in the RUN lines before each test.

For each test that fails with smt-bw, it reruns the first RUN line and
reports what smt-bw answered and why (the operator it cannot encode).

Usage: python3 -I scratch/run_cex_suite.py
Environment: SEAHORN_BUILDS (default ~/builds/seahorn), BUILD (default build),
LIT (default ~/opt/venvs/lit/bin/lit).
Prints one line per solver: CEX smt-z3 P/N passed; CEX smt-bw P/N passed,
F failed: each with its reason. Exits non-zero if smt-z3 fails a test, or
smt-bw fails one without answering unknown.
"""
import os
import re
import subprocess
import sys
import tempfile

BUILDS = os.environ.get("SEAHORN_BUILDS", os.path.expanduser("~/builds/seahorn"))
RUN = os.path.join(BUILDS, os.environ.get("BUILD", "build"), "run")
SUITE = os.path.join(RUN, "share", "seahorn", "test", "cex")
LIT = os.environ.get("LIT", os.path.expanduser("~/opt/venvs/lit/bin/lit"))
ENV = dict(os.environ,
           PATH=os.path.join(RUN, "bin") + ":/opt/homebrew/opt/llvm@18/bin:" +
           os.environ["PATH"])


def tests():
    """The tests lit runs: .c files not excluded in lit.local.cfg"""
    cfg = open(os.path.join(SUITE, "lit.local.cfg")).read()
    excludes = re.search(r"config\.excludes\s*=\s*\[(.*?)\]", cfg, re.S).group(1)
    excluded = set(re.findall(r"'([^']+)'", excludes))
    return sorted(f for f in os.listdir(SUITE) if f.endswith(".c") and f not in excluded)


def run_lines(test):
    return [l.split("RUN:", 1)[1].strip()
            for l in open(os.path.join(SUITE, test)) if "RUN:" in l]


def main():
    status = 0
    for solver in ["smt-z3", "smt-bw"]:
        passed, failed = [], []
        for t in tests():
            for line in run_lines(t):
                for h in re.findall(r"--cex=(\S+)", line):
                    if os.path.exists(h):
                        os.remove(h)
            p = subprocess.run([LIT, "-v", f"-Dcex_bmc_opts=--horn-bmc-solver={solver}",
                                os.path.join(SUITE, t)], env=ENV, cwd=tempfile.gettempdir(),
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            if f"--horn-bmc-solver={solver}" not in p.stdout:
                print(f"ERROR: lit did not pass the solver option to {t}")
                return 1
            if re.search(r"^PASS: ", p.stdout, re.M):
                passed.append(t)
                continue
            # -- why: rerun the first RUN line (the BMC run), keeping its output
            first = run_lines(t)[0].split(">")[0]
            cmd = (first.replace("%solve", f"sea fpf -m64 --log=cex --horn-bmc-solver={solver}")
                   .replace("%s", os.path.join(SUITE, t)))
            q = subprocess.run(cmd, shell=True, env=ENV, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True)
            answer = (re.findall(r"^(sat|unsat|unknown)$", q.stdout, re.M) or ["none"])[-1]
            why = re.search(r"cannot encode an assertion, so checks answer unknown: "
                            r"(?:[^:]*: )?(\w+)\(", q.stdout)
            reason = answer + (f" on {why.group(1)}" if why else "")
            failed.append((t, reason))
            if solver == "smt-z3" or answer != "unknown":
                status = 1
        total = len(passed) + len(failed)
        line = f"CEX {solver} {len(passed)}/{total} passed"
        if failed:
            line += f", {len(failed)} failed: " + "; ".join(f"{t}: {r}" for t, r in failed)
        print(line)
    return status


if __name__ == "__main__":
    sys.exit(main())
