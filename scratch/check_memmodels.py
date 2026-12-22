#!/usr/bin/env python3
"""Plan 2.1: judge run_memmodels.sh's output (the verify_all row memmodels).

For each set of struct memory options (a directory DIR/SET, its options in
DIR/SET/options):
  S1 answers, for each suite (opsem, opsem2) on its own:
     - compare_answers.py printed a summary with more than 0 SAME;
     - 0 DIFFERENT;
     - every BW-UNKNOWN's smt-bw run printed Bitwuzla's "Equality over
       constant arrays not fully supported yet" (the known limitation;
       rerun_lit_tests.py records it after '::');
     - rerun_lit_tests.py expanded every RUN line: no CANNOT-EXPAND or
       SUBST-MISMATCH, and its summary line says 0 mismatched;
     - each option is on every solving command of each lit run (it reached
       seahorn; that it took effect is shown by check_traces.py's struct
       values, MEM_OPT).
  S2 encoding: the smt-bw run with --horn-bw-check-encoding: more than 0
     SAME, 0 DIFFERENT, UNDECIDED, UNCHECKED and NOT-ENCODED; one log writer
     (seahorn process) per solving command; and the same lit results as the
     run without the check (a crash in the check would change them).
  vec2: scratch/memmodels/vec2.ll (a struct term reaches the solver): smt-bw
     says it cannot encode an assertion and answers unknown, exit 0.
Negative controls (S5): doctored copies of the first set's data must each
fail: a DIFFERENT answer, opsem2's comparison missing, an option missing
from a solving command, a BW-UNKNOWN without the warning, a NOT-ENCODED
formula, a mismatched expansion, the checked run's lit results changed, and
vec2 answered sat.

Usage: python3 -I scratch/check_memmodels.py DIR [SET ...]
Prints MEMMODELS lines and MEMMODELS PASS or FAIL; exits 1 on FAIL.
"""
import os
import re
import sys

WARNING = "Equality over constant arrays not fully supported yet"
SUITES = ("opsem", "opsem2")
SOLVERS = ("smt-z3", "smt-bw")
# -- (tracking-mem alone leaves the default manager, BvOpSem2.cc:2871-2889,
# -- so it is not a struct model: run it by name if wanted)
SETS = ["widemem", "extra-widemem", "fatmem", "tracking"]


def read(path):
    try:
        return open(path, errors="replace").read()
    except OSError:
        return None


def load(d):
    """The texts one set's checks read, by name"""
    data = {"options": read(os.path.join(d, "options")),
            "lit": read(os.path.join(d, "lit.log")),
            "checked": read(os.path.join(d, "checked.log")),
            "encoding": read(os.path.join(d, "encoding.log")),
            "vec2-smt-bw": read(os.path.join(d, "vec2-smt-bw.log"))}
    for suite in SUITES:
        data[f"compare-{suite}"] = read(os.path.join(d, f"compare-{suite}.txt"))
        for s in SOLVERS:
            data[f"answers-{suite}-{s}"] = read(os.path.join(d, f"answers-{suite}-{s}.txt"))
            data[f"log-{suite}-{s}"] = read(os.path.join(d, f"{suite}-{s}.log"))
        data[f"log-{suite}-smt-bw-checked"] = read(os.path.join(d, f"{suite}-smt-bw-checked.log"))
    return data


def solving_commands(log, solver):
    """The executed seahorn/sea commands of a lit log that carry the solver flag"""
    return [c for c in re.findall(r"^# executed command: (.*)$", log, re.M)
            if re.search(r"/(seahorn|sea) ", c) and f"--horn-bmc-solver={solver}" in c]


def lit_result(text, tag):
    """the lit pass/fail summary of run_baseline_0.2.sh's line for tag"""
    m = re.search(r"^" + re.escape(tag) + r" \|.*\| *(.*)$", text or "", re.M)
    return m.group(1).strip() if m else None


def judge(data):
    """(problems, summary) for one set"""
    problems, counts = [], {}
    for key, text in data.items():
        if text is None:
            problems.append(f"missing {key}")
    if problems:
        return problems, "missing files"
    flags = data["options"].split()
    if not flags:
        return ["no options"], "no options"
    # -- S1: answers, suite by suite
    for suite in SUITES:
        cmp = data[f"compare-{suite}"]
        last = re.search(r"^all RUN lines: (\{.*\})$", cmp, re.M)
        mine = dict((k, int(n)) for k, n in
                    re.findall(r"'([A-Z0-9-]+)': (\d+)", last.group(1))) if last else {}
        if mine.get("SAME", 0) == 0:
            problems.append(f"{suite}: no SAME line (comparison {mine or 'missing'})")
        for k, n in mine.items():
            counts[k] = counts.get(k, 0) + n
        for name in re.findall(r"^DIFFERENT\s+(\S+)", cmp, re.M):
            problems.append(f"{suite}: DIFFERENT {name}")
        answers = data[f"answers-{suite}-smt-bw"]
        for name in re.findall(r"^BW-UNKNOWN\s+(\S+)", cmp, re.M):
            line = re.search(r"^\S+\s+rc=.* " + re.escape(name) + r" :: (.*)$", answers, re.M)
            if not line or WARNING not in line.group(1):
                problems.append(f"{suite}: BW-UNKNOWN {name} without the constant-array warning")
        for s in SOLVERS:
            ans = data[f"answers-{suite}-{s}"]
            bad = re.findall(r"^(CANNOT-EXPAND|SUBST-MISMATCH) (\S+)", ans, re.M)
            mism = re.search(r"expansions checked on \d+ lines lit ran, (\d+) mismatched", ans)
            if bad or not mism or mism.group(1) != "0":
                problems.append(f"{suite}-{s}: RUN lines not all rerun "
                                f"({len(bad)} not expanded, mismatched: {mism.group(1) if mism else 'no summary'})")
            cmds = solving_commands(data[f"log-{suite}-{s}"], s)
            with_opts = [c for c in cmds
                         if all(re.search(re.escape(f) + r"( |$)", c) for f in flags)]
            if not cmds or len(with_opts) != len(cmds):
                problems.append(f"{suite}-{s}: {len(with_opts)} of {len(cmds)} solving commands have {' '.join(flags)}")
    # -- S2: the formula check
    verdicts, writers = {}, set()
    for line in data["encoding"].splitlines():
        f = line.split("\t")
        if len(f) >= 3:
            verdicts[f[0]] = verdicts.get(f[0], 0) + 1
            writers.add(f[2])
    if verdicts.get("SAME", 0) == 0:
        problems.append("formula check: nothing SAME")
    for bad in ("DIFFERENT", "UNDECIDED", "UNCHECKED", "NOT-ENCODED"):
        if verdicts.get(bad, 0):
            problems.append(f"formula check: {verdicts[bad]} {bad}")
    checked = sum(len(solving_commands(data[f"log-{suite}-smt-bw-checked"], "smt-bw"))
                  for suite in SUITES)
    if checked == 0 or len(writers) != checked:
        problems.append(f"formula check: {len(writers)} seahorn runs wrote to the log, "
                        f"of {checked} solving commands")
    for suite in SUITES:
        plain = lit_result(data["lit"], f"{suite}-smt-bw")
        with_check = lit_result(data["checked"], f"{suite}-smt-bw-checked")
        if plain is None or plain != with_check:
            problems.append(f"formula check: {suite}'s lit results changed ({plain} vs {with_check})")
    # -- vec2: refused, unknown, exit 0
    v = data["vec2-smt-bw"]
    vans = (re.findall(r"^(sat|unsat|unknown)$", v, re.M) or ["none"])[-1]
    refused = "cannot encode an assertion" in v
    vrc = (re.findall(r"^rc (\S+)$", v, re.M) or ["?"])[-1]
    if vans != "unknown" or not refused or vrc != "0":
        problems.append(f"vec2.ll smt-bw: {vans}, rc {vrc}, refusal {'seen' if refused else 'NOT seen'}")
    summary = (f"RUN lines {', '.join(f'{k} {v}' for k, v in sorted(counts.items()))}; "
               f"formula check {', '.join(f'{k} {v}' for k, v in sorted(verdicts.items()))} "
               f"from {len(writers)} of {checked} runs; vec2.ll smt-bw {vans}")
    return problems, summary


def controls(data):
    """Doctored copies of one set's data; each must fail (S5)"""
    out = []

    def must_fail(label, key, new):
        # -- a control that could not be built counts as passed (bad)
        if new is None or new == data[key]:
            out.append((label + " (could not be built)", False))
            return
        d = dict(data)
        d[key] = new
        probs, _ = judge(d)
        out.append((label, bool(probs)))

    must_fail("a DIFFERENT answer", "compare-opsem",
              data["compare-opsem"] + "DIFFERENT  doctored.c#1  z3=sat (rc 0)  bw=unsat (rc 0)\n")
    must_fail("opsem2's comparison missing", "compare-opsem2",
              re.sub(r"^(all|first) RUN lines: .*$", r"\1 RUN lines: {}", data["compare-opsem2"], flags=re.M))
    flag = data["options"].split()[-1]
    must_fail("a solving command without an option", "log-opsem-smt-bw",
              re.sub(r"(^# executed command: .*--horn-bmc-solver=smt-bw.*?) " + re.escape(flag) + r"(?= |$)",
                     r"\1", data["log-opsem-smt-bw"], count=1, flags=re.M))
    must_fail("a BW-UNKNOWN without the warning", "answers-opsem-smt-bw",
              data["answers-opsem-smt-bw"].replace(WARNING, "some other reason")
              if re.search(r"^BW-UNKNOWN", data["compare-opsem"], re.M) else None)
    must_fail("a NOT-ENCODED formula", "encoding",
              data["encoding"] + "NOT-ENCODED\t0ms\tpid 1\tdoctored\n")
    must_fail("a mismatched expansion", "answers-opsem-smt-z3",
              re.sub(r"(lines lit ran, )0( mismatched)", r"\g<1>1\2", data["answers-opsem-smt-z3"]))
    must_fail("the checked run's lit results changed", "checked",
              re.sub(r"^(opsem-smt-bw-checked \|.*\| *)Passed", r"\1Passed: 0; Passed",
                     data["checked"], count=1, flags=re.M))
    must_fail("vec2.ll answered sat", "vec2-smt-bw",
              re.sub(r"^unknown$", "sat", data["vec2-smt-bw"], flags=re.M))
    return out


def main():
    root = sys.argv[1]
    sets = sys.argv[2:] or SETS
    ok = True
    first = None
    for st in sets:
        data = load(os.path.join(root, st))
        probs, summary = judge(data)
        print(f"MEMMODELS {st}: {'OK' if not probs else 'FAIL'}: {summary}")
        for p in probs:
            print(f"  problem: {p}")
        ok &= not probs
        if first is None and not probs:
            first = (st, data)
    if first is None:
        print("MEMMODELS controls: not run (no set passed)")
        ok = False
    else:
        res = controls(first[1])
        for label, failed in res:
            print(f"MEMMODELS control ({first[0]}): {label} -> "
                  f"{'FAILED (good)' if failed else 'PASSED (bad)'}")
        ok &= all(f for _, f in res)
    print(f"MEMMODELS {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
