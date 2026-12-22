#!/usr/bin/env python3
"""Plan 2.3: judge run_vacuity.sh's output (the verify_all row vacuity).

A run's report lines are opsem's vacuity/assertion lines (reportDoAssert,
BvOpSem2.cc), as rerun_lit_tests.py prints them with REPORTS=1. They are
grouped by assertion: a vacuity line starts a group, and its assertion line
(same place) joins it; an assertion line on its own (a back-edge assertion
has no vacuity check) is a group of its own.

U1 default unchanged: DIR/default (no vacuity-solver option) against
   BASELINE (the binary before the change), opsem2, BMC solvers smt-bw and
   smt-z3: the same RUN lines, answers and report lines; more than 0 lines.
U2/U3 same verdicts, for opsem2 and opsem, modes all and inc: per RUN line,
   - the BMC answer and exit code are the same for the three vacuity
     solvers (z3, smt-z3, smt-bw);
   - smt-bw's report lines equal z3's, group by group, except
     BW-UNKNOWN: smt-bw's group ends in "(unknown)" where z3's decided, the
       lines before it equal, and the run printed Bitwuzla's constant-array
       warning;
     Z3-UNKNOWN: z3's group ends in "(unknown)" where smt-bw decided, the
       lines before it equal, and smt-z3's group equals smt-bw's;
   - smt-z3's report lines equal z3's, except Z3-UNKNOWN as above;
   - more than 0 report lines per suite and mode (z3), for a suite with a
     test that calls a checked assertion (verifier.assert, sea.assert.if,
     __VERIFIER_assert). Changed 2026-12-01, after the first full run:
     no opsem test calls one (its 8 files only declare verifier.assert),
     so opsem's count is reported, not required; see the plan 2.3
     journal entry (U3 not met as written);
   - the lit results are the same for the three vacuity solvers;
   - every RUN line was rerun (no CANNOT-EXPAND or SUBST-MISMATCH,
     0 mismatched), and every solving command of the lit runs carries the
     options (the vacuity solver; -inc in mode inc; for opsem, the check).
U5 formula check, DIR/checked-*: 0 DIFFERENT, UNDECIDED, UNCHECKED,
   NOT-ENCODED; more than 0 SAME; the smt-bw runs check more formulas than
   the z3 run (the option took effect). Guard: their lit results equal those
   of the runs without the check.
U6 hand inputs, DIR/hand: each log's report lines (without the place) are
   its EXPECT line's; smt-bw's runs exit 0. clam.log: smt-bw where Bitwuzla
   is not compiled in exits 1 with "No Bitwuzla found" and no report line
   (required with REQUIRE_CLAM=1; else "not run" is reported).
   Each run with an unknown check also holds that check's dump
   (--log=opsem.dump.incassert, the context's toSmtLib): its formula (with
   "(assert"), or, where the Bitwuzla adapter refused a term (its warning
   "Bitwuzla cannot encode an assertion"), the adapter's line saying why no
   formula is written. (Changed before the code first ran, after the early
   review of plan 2.3: the adapter never prints a formula without a term it
   refused, as that would be another formula.)
U4 random programs, DIR/random.log: "RANDOM PROGRAMS PASS".
Negative controls: doctored copies of the data must each fail.
QUICK=1 (run_vacuity.sh's quick mode): opsem2 only, U1 over the RUN lines
   rerun, no U4, U5, clam.log (build-clam is not rebuilt per planted bug) or
   controls.

Usage: python3 -I scratch/check_vacuity.py DIR [BASELINE]
Prints VACUITY lines and VACUITY PASS or FAIL; exits 1 on FAIL.
"""
import json
import os
import re
import sys

# -- seahorn/test/<suite>: does a test call a checked assertion?
SEA_TEST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "seahorn", "test")
CALLS = re.compile(r"call[^;\n]*@(verifier\.assert|sea\.assert\.if)\b|__VERIFIER_assert\s*\(")


def assertion_calls(suite):
    """number of files in seahorn/test/<suite> that call a checked assertion"""
    n = 0
    for d, _, fs in os.walk(os.path.join(SEA_TEST, suite)):
        for f in fs:
            if f.endswith((".c", ".cpp", ".ll")):
                with open(os.path.join(d, f), errors="replace") as h:
                    n += bool(CALLS.search(h.read()))
    return n

# -- what the Bitwuzla adapter's to_smt_lib writes instead of a formula
# -- after it refused a term (BitwuzlaSolverImpl.cc, to_smt_lib)
NO_FORMULA = "; Bitwuzla adapter: no formula written: "

WARNING = "Equality over constant arrays not fully supported yet"
QUICK = os.environ.get("QUICK") == "1"
SUITES = ("opsem2",) if QUICK else ("opsem2", "opsem")
MODES = ("all", "inc")
VSS = ("z3", "smt-z3", "smt-bw")
LINE = re.compile(r"^(vacuity|assertion) (passed|failed) \((sat|unsat|unknown)\)\s*(.*)$")


def read(path):
    try:
        return open(path, errors="replace").read()
    except OSError:
        return None


def runs(text):
    """{TEST#k: {answer, rc, why, reports}} of a rerun_lit_tests.py output"""
    out = {}
    for m in re.finditer(r"^\S+\s+rc=(\S+) ans=(\[.*?\]) expect=\[.*?\] (\S+) :: (.*)$",
                         text or "", re.M):
        ans = re.findall(r"'(\w+)'", m.group(2))
        out[m.group(3)] = {"answer": ans[-1] if ans else "none", "rc": m.group(1),
                           "why": m.group(4), "reports": None}
    for m in re.finditer(r"^REPORTS (\S+) :: (.*)$", text or "", re.M):
        if m.group(1) in out:
            out[m.group(1)]["reports"] = json.loads(m.group(2))
    return out


def groups(reports):
    """report lines grouped by assertion (module docstring)"""
    gs = []
    for line in reports:
        m = LINE.match(line)
        kind, where = (m.group(1), m.group(4)) if m else ("?", line)
        if (kind == "assertion" and gs and gs[-1][0] == where
                and len(gs[-1][1]) == 1 and gs[-1][1][0].startswith("vacuity")):
            gs[-1][1].append(line)
        else:
            gs.append((where, [line]))
    return gs


def ends_unknown_where_other_decides(a, b):
    """group a ends in an unknown where group b decided; the lines before agree"""
    j = len(a) - 1
    return (a[-1].split(")")[0].endswith("(unknown") and j < len(b)
            and a[:j] == b[:j] and a[j].split()[0] == b[j].split()[0]
            and not b[j].split(")")[0].endswith("(unknown"))


def compare(z, s, b, bwhy):
    """verdict of one RUN line: z3's, smt-z3's and smt-bw's report lines"""
    gz, gs, gb = groups(z), groups(s), groups(b)
    if not (len(gz) == len(gs) == len(gb)) or \
            any(not (x[0] == y[0] == w[0]) for x, y, w in zip(gz, gs, gb)):
        return "DIFFERENT"
    verdicts = set()
    for (_, lz), (_, ls), (_, lb) in zip(gz, gs, gb):
        # -- smt-bw against z3
        if lb == lz:
            pass
        elif ends_unknown_where_other_decides(lb, lz) and WARNING in bwhy:
            verdicts.add("BW-UNKNOWN")
        elif ends_unknown_where_other_decides(lz, lb) and ls == lb:
            verdicts.add("Z3-UNKNOWN")
        else:
            return "DIFFERENT"
        # -- smt-z3 against z3
        if ls != lz and not (ends_unknown_where_other_decides(lz, ls) and ls == lb):
            return "DIFFERENT"
    return "+".join(sorted(verdicts)) or "SAME"


def lit_result(text, tag):
    m = re.search(r"^" + re.escape(tag) + r" \|.*\| *(.*)$", text or "", re.M)
    return m.group(1).strip() if m else None


def solving_commands(log):
    return [c for c in re.findall(r"^# executed command: (.*)$", log or "", re.M)
            if re.search(r"/(seahorn|sea) ", c) and "--horn-bmc-solver=" in c]


def rerun_problems(text, label):
    p = []
    bad = re.findall(r"^(CANNOT-EXPAND|SUBST-MISMATCH) (\S+)", text or "", re.M)
    mism = re.search(r"expansions checked on \d+ lines lit ran, (\d+) mismatched", text or "")
    if bad or not mism or mism.group(1) != "0":
        p.append(f"{label}: RUN lines not all rerun ({len(bad)} not expanded, "
                 f"mismatched: {mism.group(1) if mism else 'no summary'})")
    return p


def load(root, baseline):
    data = {}
    for mode in MODES:
        for vs in VSS:
            d = os.path.join(root, f"{mode}-{vs}")
            data[f"{mode}-{vs}/lit"] = read(os.path.join(d, "lit.log"))
            for suite in SUITES:
                data[f"{mode}-{vs}/answers-{suite}"] = read(os.path.join(d, f"answers-{suite}-smt-bw.txt"))
                data[f"{mode}-{vs}/log-{suite}"] = read(os.path.join(d, f"{suite}-smt-bw.log"))
    for s in ("smt-bw", "smt-z3"):
        data[f"default/answers-{s}"] = read(os.path.join(root, "default", f"answers-opsem2-{s}.txt"))
        data[f"baseline/answers-{s}"] = (read(os.path.join(baseline, f"answers-opsem2-{s}.txt"))
                                        if baseline else "")
    for mv in () if QUICK else ("all-smt-bw", "inc-smt-bw", "all-z3"):
        d = os.path.join(root, f"checked-{mv}")
        data[f"checked-{mv}/encoding"] = read(os.path.join(d, "encoding.log"))
        data[f"checked-{mv}/lit"] = read(os.path.join(d, "lit.log"))
    hand = os.path.join(root, "hand")
    for f in sorted(os.listdir(hand)) if os.path.isdir(hand) else []:
        data[f"hand/{f}"] = read(os.path.join(hand, f))
    if not QUICK:
        data["random"] = read(os.path.join(root, "random.log"))
    return data


def judge(data, baseline):
    problems, info = [], []
    missing = [k for k, v in data.items() if v is None]
    if missing:
        return [f"missing {k}" for k in missing], ["missing files"]
    # -- U1
    if baseline:
        for s in ("smt-bw", "smt-z3"):
            old, new = runs(data[f"baseline/answers-{s}"]), runs(data[f"default/answers-{s}"])
            diff = [n for n in sorted(set(new) if QUICK else set(old) | set(new))
                    if n not in old or n not in new
                    or (old[n]["answer"], old[n]["reports"]) != (new[n]["answer"], new[n]["reports"])]
            lines = sum(len(r["reports"] or []) for r in new.values())
            if diff or lines == 0 or not new:
                problems.append(f"U1 {s}: {len(diff)} RUN lines differ from the baseline "
                                f"({', '.join(diff[:5])}), {lines} report lines")
            info.append(f"U1 {s}: {len(new)} RUN lines, {len(diff)} different, {lines} report lines")
            problems += rerun_problems(data[f"default/answers-{s}"], f"U1 default {s}")
    else:
        info.append("U1: no baseline given, not checked")
    # -- U2/U3
    for suite in SUITES:
        for mode in MODES:
            label = f"{suite} {mode}"
            r = {vs: runs(data[f"{mode}-{vs}/answers-{suite}"]) for vs in VSS}
            for vs in VSS:
                problems += rerun_problems(data[f"{mode}-{vs}/answers-{suite}"], f"{label} {vs}")
                cmds = solving_commands(data[f"{mode}-{vs}/log-{suite}"])
                want = [f"--horn-bv2-vacuity-solver={vs}"]
                if mode == "inc":
                    want.append("--horn-bv2-vacuity-check-inc")
                if suite == "opsem":
                    want.append("--horn-bv2-vacuity-check=all")
                good = [c for c in cmds if all(re.search(re.escape(w) + r"( |$)", c) for w in want)]
                if not cmds or len(good) != len(cmds):
                    problems.append(f"{label} {vs}: {len(good)} of {len(cmds)} solving commands "
                                    f"have {' '.join(want)}")
            lits = {vs: lit_result(data[f"{mode}-{vs}/lit"], f"{suite}-smt-bw") for vs in VSS}
            if None in lits.values() or len(set(lits.values())) != 1:
                problems.append(f"{label}: lit results differ: {lits}")
            names = set(r["z3"]) | set(r["smt-z3"]) | set(r["smt-bw"])
            counts, lines = {}, 0
            for n in sorted(names):
                if any(n not in r[vs] or r[vs][n]["reports"] is None for vs in VSS):
                    v = "DIFFERENT"
                elif len({(r[vs][n]["answer"], r[vs][n]["rc"]) for vs in VSS}) != 1:
                    v = "DIFFERENT"
                else:
                    v = compare(r["z3"][n]["reports"], r["smt-z3"][n]["reports"],
                                r["smt-bw"][n]["reports"], r["smt-bw"][n]["why"])
                    lines += len(r["z3"][n]["reports"])
                counts[v] = counts.get(v, 0) + 1
                if v == "DIFFERENT":
                    problems.append(f"{label}: DIFFERENT {n}")
                elif v != "SAME":
                    info.append(f"{label}: {v} {n}")
            if lines == 0:
                calls = assertion_calls(suite)
                if calls:
                    problems.append(f"{label}: no report lines ({calls} tests call a checked assertion)")
                else:
                    info.append(f"{label}: no report lines; no {suite} test calls a checked "
                                f"assertion (U3 not met as written)")
            info.append(f"{label}: RUN lines {', '.join(f'{k} {c}' for k, c in sorted(counts.items()))}; "
                        f"{lines} report lines (z3); lit {lits['smt-bw']}")
    # -- U5
    same = {}
    for mv in () if QUICK else ("all-smt-bw", "inc-smt-bw", "all-z3"):
        verdicts = {}
        for line in data[f"checked-{mv}/encoding"].splitlines():
            f = line.split("\t")
            if len(f) >= 3:
                verdicts[f[0]] = verdicts.get(f[0], 0) + 1
        same[mv] = verdicts.get("SAME", 0)
        if same[mv] == 0:
            problems.append(f"U5 {mv}: nothing SAME")
        for bad in ("DIFFERENT", "UNDECIDED", "UNCHECKED", "NOT-ENCODED"):
            if verdicts.get(bad):
                problems.append(f"U5 {mv}: {verdicts[bad]} {bad}")
        mode, vs = mv.split("-", 1)
        for suite in SUITES:
            a = lit_result(data[f"checked-{mv}/lit"], f"{suite}-smt-bw")
            b = lit_result(data[f"{mode}-{vs}/lit"], f"{suite}-smt-bw")
            if a is None or a != b:
                problems.append(f"U5 {mv}: {suite}'s lit results changed by the check ({b} vs {a})")
        info.append(f"U5 {mv}: formula check {', '.join(f'{k} {c}' for k, c in sorted(verdicts.items()))}")
    for mv in () if QUICK else ("all-smt-bw", "inc-smt-bw"):
        if same[mv] <= same["all-z3"]:
            problems.append(f"U5 {mv}: {same[mv]} formulas checked, not more than "
                            f"with z3 ({same['all-z3']}): did the option take effect?")
    # -- U6
    hand = [k for k in data if k.startswith("hand/") and k != "hand/clam.log"]
    if not hand:
        problems.append("U6: no hand-input logs")
    ok = 0
    for k in hand:
        t = data[k]
        m = re.search(r"^# expect: ; EXPECT (.*?) => (.*)$", t, re.M)
        rc = (re.findall(r"^rc (\S+)$", t, re.M) or ["?"])[-1]
        if not m:
            problems.append(f"U6 {k}: no expectation")
            continue
        vs = m.group(1).split()[-1]
        want = [w.strip() for w in m.group(2).split(";")]
        got = [" ".join(x[:2]) + f" ({x[2]})" for x in
               re.findall(r"^(?:Info|Error): (vacuity|assertion) (passed|failed) \((sat|unsat|unknown)\)",
                          re.sub(r"\x1b\[[0-9;]*m", "", t), re.M)]
        dump = t.split("# dump ", 1)[1] if "# dump " in t else ""
        refused = "Bitwuzla cannot encode an assertion" in t
        dumped = (NO_FORMULA in dump) if refused else ("(assert" in dump)
        if got != want or (vs == "smt-bw" and rc != "0"):
            problems.append(f"U6 {k}: {got}, rc {rc}; expected {want}")
        elif any(g.endswith("(unknown)") for g in got) and not dumped:
            problems.append(f"U6 {k}: an unknown check, but no "
                            + ("reason" if refused else "formula") + " dumped")
        else:
            ok += 1
    clam = data.get("hand/clam.log") or ""
    if QUICK:
        info.append("U6 clam: not checked (QUICK)")
    elif "not run" in clam:
        info.append("U6 clam: " + clam.strip())
        if os.environ.get("REQUIRE_CLAM") == "1":
            problems.append("U6 clam: not run")
    else:
        crc = (re.findall(r"^rc (\S+)$", clam, re.M) or ["?"])[-1]
        if crc != "1" or "No Bitwuzla found" not in clam or re.search(r"(vacuity|assertion) (passed|failed)", clam):
            problems.append(f"U6 clam: rc {crc}, message {'seen' if 'No Bitwuzla found' in clam else 'NOT seen'}")
        info.append(f"U6 clam: rc {crc}")
    info.append(f"U6: {ok} of {len(hand)} hand-input runs as expected")
    # -- U4
    if QUICK:
        return problems, info
    rnd = data["random"]
    if "RANDOM PROGRAMS PASS" not in rnd:
        problems.append("U4: random programs did not pass")
    vac = "; ".join(l for l in rnd.splitlines()
                    if re.match(r"^(programs|smt-\w+ (VAC-\S+|report lines|UNKNOWN|runs)):", l))
    info.append(f"U4: {vac}")
    return problems, info


def controls(data, baseline):
    """Doctored copies of the data: each "must fail" one must make the
    check fail; each "must pass" one (an exception the rules allow) must
    not"""
    out = []
    P, F = "assertion passed (unsat)", "assertion failed (sat)"
    V, VU = "vacuity passed (sat)", "vacuity failed (unknown)"

    def doctor(label, changes, want_fail):
        if not changes or any(k not in data or v is None or v == data[k]
                              for k, v in changes.items()):
            out.append((label + " (could not be built)", False))
            return
        d = dict(data)
        d.update(changes)
        probs, _ = judge(d, baseline)
        out.append((label, bool(probs) == want_fail))

    def report_line(key, pattern):
        """(name, line) of the first REPORTS line of data[key] matching pattern"""
        m = re.search(r"^REPORTS (\S+) :: .*" + pattern + r".*$", data.get(key) or "", re.M)
        return (m.group(1), m.group(0)) if m else (None, None)

    def edit(key, name, old, new):
        """data[key] with old replaced by new in name's REPORTS line"""
        m = re.search(r"^REPORTS " + re.escape(name) + r" :: .*$", data[key], re.M)
        return data[key].replace(m.group(0), m.group(0).replace(old, new, 1), 1) if m else None

    def vac_unknown(key, name, text=None):
        """data[key] (or text) with name's first vacuity line made unknown and
        its assertion line dropped, as a real unknown does"""
        text = data[key] if text is None else text
        m = re.search(r"^REPORTS " + re.escape(name) + r" :: (.*)$", text, re.M)
        if not m:
            return None
        lines = json.loads(m.group(1))
        for i, line in enumerate(lines):
            if line.startswith(V):
                where = line[len(V):]
                lines[i] = VU + where
                if i + 1 < len(lines) and lines[i + 1].startswith("assertion") and \
                        lines[i + 1].split(")", 1)[1] == where:
                    del lines[i + 1]
                break
        new = f"REPORTS {name} :: {json.dumps(lines)}"
        return text.replace(m.group(0), new, 1)

    def add_warning(text, name):
        """text with Bitwuzla's constant-array warning as name's reason"""
        return re.sub(r"^(\S+\s+rc=.* " + re.escape(name) + r" :: ).*$",
                      lambda m: m.group(1) + repr([WARNING]), text, count=1, flags=re.M)

    bw, z3, sz = "all-smt-bw/answers-opsem2", "all-z3/answers-opsem2", "all-smt-z3/answers-opsem2"
    n, _ = report_line(bw, re.escape(P))
    doctor("smt-bw says an assertion fails where z3 says it holds",
           {bw: edit(bw, n, P, F)} if n else {}, True)
    n, _ = report_line(bw, re.escape(V))
    doctor("a smt-bw unknown without the constant-array warning",
           {bw: vac_unknown(bw, n)} if n else {}, True)
    doctor("a smt-bw unknown with the warning (allowed)",
           {bw: add_warning(vac_unknown(bw, n), n)} if n else {}, False)
    n, _ = report_line(z3, re.escape(V))
    doctor("a z3 unknown that smt-z3 confirms (allowed)",
           {z3: vac_unknown(z3, n)} if n else {}, False)
    doctor("a z3 unknown that smt-z3 does not confirm",
           {z3: vac_unknown(z3, n), sz: vac_unknown(sz, n)} if n else {}, True)
    # -- (opsem2: opsem has no report line to drop)
    k = "all-smt-bw/answers-opsem2"
    doctor("a missing report line",
           {k: re.sub(r'^(REPORTS \S+ :: \[)"[^"]*"(, )?', r"\1", data[k], count=1, flags=re.M)}, True)
    empty = {f"all-{vs}/answers-opsem2": re.sub(r"^(REPORTS \S+ :: ).*$", r"\1[]",
                                               data[f"all-{vs}/answers-opsem2"], flags=re.M)
             for vs in ("z3", "smt-z3", "smt-bw")}
    doctor("opsem2 with no report line at all (its tests call checked assertions)", empty, True)
    k = "all-smt-bw/log-opsem"
    doctor("a solving command without the vacuity solver",
           {k: re.sub(r"(^# executed command: .*?) --horn-bv2-vacuity-solver=smt-bw(?= |$)", r"\1",
                      data[k], count=1, flags=re.M)}, True)
    k = "checked-all-smt-bw/encoding"
    doctor("a DIFFERENT formula", {k: data[k] + "DIFFERENT\t0ms\tpid 1\tdoctored\n"}, True)
    doctor("no more formulas than with z3 (option without effect)",
           {k: data["checked-all-z3/encoding"]}, True)
    hand = sorted(h for h in data if h.startswith("hand/") and h != "hand/clam.log"
                  and re.search(r"^# expect: .*smt-bw => .*unknown", data[h] or "", re.M))
    doctor("a hand input's unknown printed as passed",
           {hand[0]: re.sub(r"^(?:Info|Error): (vacuity|assertion) failed \(unknown\)",
                            r"Info: \1 passed (sat)", data[hand[0]], flags=re.M)}
           if hand else {}, True)
    refused = sorted(h for h in hand if NO_FORMULA in (data[h] or ""))
    doctor("a refused term's dump without the adapter's reason",
           {refused[0]: data[refused[0]].replace(NO_FORMULA, "; ")} if refused else {}, True)
    formula = sorted(h for h in hand if h not in refused and "(assert" in (data[h] or ""))
    doctor("an unknown check's dump without its formula",
           {formula[0]: data[formula[0]].replace("(assert", "(check")} if formula else {}, True)
    if baseline:
        k = "baseline/answers-smt-bw"
        n, _ = report_line(k, re.escape(V))
        doctor("a default run that differs from the baseline",
               {k: edit(k, n, V, "vacuity failed (unsat)")} if n else {}, True)
    doctor("random programs failed",
           {"random": data["random"].replace("RANDOM PROGRAMS PASS", "RANDOM PROGRAMS FAIL (1 problems)")},
           True)
    return out


def main():
    root = sys.argv[1]
    baseline = sys.argv[2] if len(sys.argv) > 2 else None
    data = load(root, baseline)
    probs, info = judge(data, baseline)
    for i in info:
        print(f"VACUITY {i}")
    for p in probs:
        print(f"VACUITY problem: {p}")
    ok = not probs
    if ok and not QUICK:
        for label, failed in controls(data, baseline):
            print(f"VACUITY control: {label} -> {'as required' if failed else 'NOT as required'}")
            ok &= failed
    else:
        print("VACUITY controls: not run (" + ("QUICK" if QUICK else "the data did not pass") + ")")
    print(f"VACUITY {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
