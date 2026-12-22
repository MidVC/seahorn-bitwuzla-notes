"""Judges a run of bench_run.py against plan 4.1's pass criteria (journal
2026-12-02-step-4.1-benchmarks.md, B1 to B9) and prints its tables.

Usage: python3 -I scratch/bench_check.py MANIFEST OUT [options]
  --tag TAG          the timed runs (default timed)
  --ids FILE         only these tasks (default: the whole manifest)
  --solvers A,B,...  (default smt-bw,smt-z3,z3)
  --limit S          the runs' time limit (default 120)
  --mem-gb G         their memory guard (default 12)
  --explained FILE   id<TAB>why: tasks with verdict true that may be sat
                     although neither U nor M (below) is seen
  --reference DIR    another run (its TAG.tsv): every answer both decided
                     must be equal
  --formulas TAG     the formula-check runs (smt-bw, @ENC files)
  --models TAG       the check-model runs: every task smt-bw answered sat
  --slow-limit S     the time limit of those two (default 300)
  --repeat TAG       the repeated runs (B8): the tasks pick-repeat 50 gives
  --pick-repeat N    print the repeat subset (B8's rule) and stop
  --confirm TAG      smt-z3 again, longer, on each task only smt-bw decided
  --confirm-limit S  its time limit (default 600)
  --pick-confirm     print those tasks and stop
  --classes FILE     write id<TAB>solver<TAB>class for every timed run

Prints "BENCH ..." lines, then "BENCH PASS" or "BENCH FAIL" with each
problem. Classes (bench_run.py's rows hold only what was seen):
  fe-timeout, fe-error, not-run   the front end did not give a bitcode
  timeout, memout                 killed at the limit (even with an answer)
  error                           non-zero exit, several answers, or none
  sat, unsat, unknown             the one answer of a clean exit
  discharged                      no answer; seahorn says no assertion or
                                  no main() is left
Only sat and unsat are solved.

A sat on a task whose verdict is true is explained (B4) by evidence of one
of SeaHorn's modeling gaps (journal, "The set, and the first smoke run"):
  U  some solver's log has "Warning: unhandled instruction" (a value
     SeaHorn made nondeterministic: llvm.abs, inline asm, ...)
  M  task.ll has a memcpy, memmove or memset with a non-constant length
     (inexact in the default memory model)
or by a line in --explained; otherwise it is a problem. U and M count only
when a Z3 engine answered sat too: a sat from smt-bw alone needs a line in
--explained (plan 4.1's fresh review).

Every definite answer of every run given (timed, repeat, formulas, models,
confirm) must agree, per task, across solvers and runs. The unsat answers on
tasks whose verdict is false, the discharges on them, and the tasks only
smt-bw decided are listed.
"""
import argparse
import hashlib
import os
import re
import statistics
import sys

DECL = "extern void __VERIFIER_error(void) __attribute__((noreturn));\n"
REPL = "void reach_error() { __VERIFIER_error(); }"
FE_COLUMNS = ["id", "fe", "wall", "rc", "sha_input", "target", "reason"]
TARGETS = {"32": "i386-pc-linux-gnu", "64": "x86_64-pc-linux-gnu"}
DEFINITION = r"\bvoid\s+reach_error\s*\(\s*(?:void)?\s*\)\s*\{"
RUN_COLUMNS = ["id", "solver", "order", "killed", "rc", "answers", "discharged", "wall",
               "bmc", "solve", "dag", "rss", "log", "load"]
CLASSES = ["sat", "unsat", "unknown", "timeout", "memout", "error", "discharged",
           "fe-timeout", "fe-error", "not-run"]
SOLVED = ("sat", "unsat")

problems = []


def problem(msg):
    problems.append(msg)


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def table(path, columns):
    """rows of a TSV whose header must be columns"""
    with open(path) as f:
        lines = [l.rstrip("\n") for l in f]
    if not lines or lines[0].split("\t") != columns:
        problem(f"{path}: header is not {columns}")
        return []
    rows = []
    for l in lines[1:]:
        cells = l.split("\t")
        if len(cells) != len(columns):
            problem(f"{path}: a row has {len(cells)} cells: {l[:80]}")
            continue
        rows.append(dict(zip(columns, cells)))
    return rows


def manifest(path):
    with open(path) as f:
        lines = [l.rstrip("\n") for l in f if not l.startswith("#")]
    head = lines[0].split("\t")
    return [dict(zip(head, l.split("\t"))) for l in lines[1:]]


def num(x):
    try:
        return float(x)
    except ValueError:
        return None


def strip_comments(text):
    """text without its comments (each becomes one space); literals kept, so
    a comment marker inside one is not a comment"""
    return re.sub(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'',
                  lambda m: " " if m.group(0).startswith("/") else m.group(0), text,
                  flags=re.S)


def rewrite_ok(orig, new):
    """'' if new is orig with only DECL added at the top and the one
    definition of reach_error replaced by REPL; else why not. (Checked by
    another method than bench_run.py's: cut at REPL, compare the ends, and
    look at what was taken out, with comments removed by a regex.)"""
    if len(re.findall(DEFINITION, strip_comments(orig))) != 1:
        return "the original has not one definition of reach_error outside comments"
    if not new.startswith(DECL):
        return "no declaration at the top"
    rest = new[len(DECL):]
    if rest.count(REPL) != 1 or DECL in rest:
        return f"{rest.count(REPL)} replaced definitions"
    before, after = rest.split(REPL)
    if not orig.startswith(before) or not orig.endswith(after) \
            or len(before) + len(after) > len(orig):
        return "the file differs outside reach_error"
    cut = orig[len(before):len(orig) - len(after)]
    mark = "\x00REPLACED\x00"
    if mark not in strip_comments(before + mark + after):
        return "what was replaced is inside a comment"
    if not re.match(r"void\s+reach_error\s*\(\s*(void)?\s*\)\s*\{", cut) \
            or not cut.endswith("}") or len(cut) > 2000:
        return f"what was replaced is not reach_error's definition: {cut[:60]!r}"
    # -- comments removed and literals blanked, so a brace in one is not counted
    cut = re.sub(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'', '""', strip_comments(cut))
    depth = 0
    for i, ch in enumerate(cut):
        depth += {"{": 1, "}": -1}.get(ch, 0)
        if depth == 0 and "{" in cut[:i + 1] and i != len(cut) - 1:
            return "what was replaced is more than one definition"
    if depth != 0:
        return "what was replaced has unbalanced braces"
    if re.search(r"\breach_error\s*\([^)]*\)\s*\{", strip_comments(after)) or \
            re.search(r"\bvoid\s+reach_error\s*\([^)]*\)\s*\{", strip_comments(before)):
        return "another definition of reach_error is left"
    return ""


MEMOP = re.compile(r"call void @llvm\.mem(?:cpy|move|set)\.[\w.]+\(")


def symbolic_memops(ll_text):
    """the memcpy/memmove/memset calls of ll_text whose length (the third
    argument) is not a constant"""
    found = []
    for m in MEMOP.finditer(ll_text):
        depth, args, cur = 1, [], ""
        for ch in ll_text[m.end():m.end() + 2000]:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    break
            if ch == "," and depth == 1:
                args.append(cur.strip())
                cur = ""
            else:
                cur += ch
        args.append(cur.strip())
        if len(args) >= 3 and re.fullmatch(r"i(32|64) %\S+", args[2]):
            found.append(m.group(0))
    return found


def classify(row, fe_status):
    if fe_status != "ok":
        return "fe-" + fe_status if fe_status in ("timeout", "error") else "not-run"
    if row["killed"] == "time":
        return "timeout"
    if row["killed"] == "mem":
        return "memout"
    if row["rc"] != "0":
        return "error"
    answers = [] if row["answers"] == "-" else row["answers"].split(",")
    if any(a not in ("sat", "unsat", "unknown") for a in answers):
        return "error"
    if len(answers) == 1:
        return answers[0]
    if len(answers) > 1:
        return "error"
    if row["discharged"] == "1":
        return "discharged"
    return "error"


def log_answers(out, row):
    text = open(os.path.join(out, row["log"]), errors="replace").read()
    answers = ",".join(re.findall(r"^(sat|unsat|unknown)$", text, re.M)) or "-"
    discharged = "1" if ("no assertion was found" in text
                         or "The program has no main() function" in text) else "0"
    stats = {}
    for name in ("BMC", "BMC.solve", "bmc.dag_sz"):
        m = re.findall(rf"^BRUNCH_STAT {re.escape(name)} (\S+)$", text, re.M)
        stats[name] = m[-1] if m else "-"
    return text, answers, discharged, stats


def pick_repeat(tasks, timed, solvers, n):
    """B8's rule: the tasks where some solver solved in at least 1 s, ranked
    by the largest such time, n of them chosen evenly"""
    cand = []
    for t in tasks:
        ts = [num(timed[(t["id"], s)]["solve"]) for s in solvers
              if (t["id"], s) in timed and timed[(t["id"], s)]["class"] in SOLVED]
        ts = [x for x in ts if x is not None and x >= 1]
        if ts:
            cand.append((max(ts), t["id"]))
    cand.sort()
    n = min(n, len(cand))
    return [cand[(k * len(cand)) // n][1] for k in range(n)] if n else []


def runs(out, tag, tasks, solvers, fe, limit, mem_gb, check_logs=True):
    """{(id, solver): row with 'class'} for TAG, with B3's checks"""
    rows = table(os.path.join(out, f"{tag}.tsv"), RUN_COLUMNS)
    ids = {t["id"] for t in tasks}
    got = {}
    for r in rows:
        key = (r["id"], r["solver"])
        if r["id"] not in ids or r["solver"] not in solvers:
            problem(f"{tag}: a row for a task or solver not in the set: {key}")
            continue
        if key in got:
            problem(f"{tag}: two rows for {key}")
            continue
        got[key] = r
    for t in tasks:
        for s in solvers:
            if (t["id"], s) not in got:
                problem(f"{tag}: no row for {(t['id'], s)}")
    guard = mem_gb * 2**30
    for (i, s), r in got.items():
        f = fe.get(i, {}).get("fe", "missing")
        if r["killed"] not in ("-", "time", "mem") or r["discharged"] not in ("0", "1") or \
                not re.fullmatch(r"-|(sat|unsat|unknown)(,(sat|unsat|unknown))*", r["answers"]):
            problem(f"{tag}: {i} {s}: a malformed row {r}")
        r["class"] = classify(r, f)
        if f != "ok":
            if r["log"] != "-" or r["answers"] != "-" or r["killed"] != "-":
                problem(f"{tag}: {i} {s}: the front end gave no bitcode ({f}), "
                        f"but the row shows a run")
            continue
        if r["log"] == "-" or not os.path.exists(os.path.join(out, r["log"])):
            problem(f"{tag}: {i} {s}: no log")
            continue
        wall, bmc, slv, rss = num(r["wall"]), num(r["bmc"]), num(r["solve"]), num(r["rss"])
        if wall is None or wall > limit + 5:
            problem(f"{tag}: {i} {s}: wall {r['wall']} over the limit {limit} + 5 s")
        if r["killed"] == "time" and wall is not None and wall < limit:
            problem(f"{tag}: {i} {s}: killed for time after {wall} s, under the limit")
        if rss is None or rss < 2**20 or rss > guard * (1.5 if r["killed"] == "mem" else 1):
            problem(f"{tag}: {i} {s}: peak memory {r['rss']} bytes is not plausible")
        if slv is not None and (bmc is None or slv > bmc + 0.01 or bmc > wall + 1):
            problem(f"{tag}: {i} {s}: BMC.solve {r['solve']} <= BMC {r['bmc']} <= "
                    f"wall {r['wall']} + 1 does not hold")
        if r["class"] in ("sat", "unsat", "unknown") and slv is None:
            problem(f"{tag}: {i} {s}: answered {r['class']} without BMC.solve")
        if check_logs:
            text, answers, discharged, stats = log_answers(out, r)
            seen = (answers, discharged, stats["BMC"], stats["BMC.solve"], stats["bmc.dag_sz"])
            if seen != (r["answers"], r["discharged"], r["bmc"], r["solve"], r["dag"]):
                problem(f"{tag}: {i} {s}: the row {(r['answers'], r['discharged'], r['bmc'], r['solve'], r['dag'])} "
                        f"is not its log's {seen}")
    return got


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest")
    ap.add_argument("out")
    ap.add_argument("--tag", default="timed")
    ap.add_argument("--ids")
    ap.add_argument("--solvers", default="smt-bw,smt-z3,z3")
    ap.add_argument("--limit", type=float, default=120)
    ap.add_argument("--mem-gb", type=float, default=12)
    ap.add_argument("--explained")
    ap.add_argument("--reference")
    ap.add_argument("--formulas")
    ap.add_argument("--models")
    ap.add_argument("--slow-limit", type=float, default=300)
    ap.add_argument("--repeat")
    ap.add_argument("--pick-repeat", type=int)
    ap.add_argument("--confirm")
    ap.add_argument("--confirm-limit", type=float, default=600)
    ap.add_argument("--pick-confirm", action="store_true")
    ap.add_argument("--classes")
    args = ap.parse_args()
    bench = os.path.dirname(os.path.abspath(args.manifest))
    out = os.path.abspath(args.out)
    solvers = args.solvers.split(",")
    tasks = manifest(args.manifest)
    if args.ids:
        want = [l.split()[0] for l in open(args.ids) if l.strip() and not l.startswith("#")]
        by_id = {t["id"]: t for t in tasks}
        tasks = [by_id[i] for i in want if i in by_id]
        if len(tasks) != len(want):
            problem("--ids names tasks not in the manifest")

    # -- B1: the files are the manifest's, and so are the inputs the run used
    for t in tasks:
        if t["task"] != "-" and sha(os.path.join(bench, t["task"])) != t["sha_task"]:
            problem(f"B1: {t['task']} differs from the manifest")
        if sha(os.path.join(bench, t["input"])) != t["sha_input"]:
            problem(f"B1: {t['input']} differs from the manifest")
    fe = {}
    for r in table(os.path.join(out, "fe.tsv"), FE_COLUMNS):
        if r["id"] in fe:
            problem(f"fe.tsv: two rows for {r['id']}")
        fe[r["id"]] = r
    by_id = {t["id"]: t for t in tasks}
    for t in tasks:
        r = fe.get(t["id"])
        if r is None:
            problem(f"fe.tsv: no row for {t['id']}")
            continue
        if r["sha_input"] != t["sha_input"]:
            problem(f"B1: {t['id']} was prepared from an input that is not the manifest's")
        if r["fe"] not in ("ok", "timeout", "error", "not-run"):
            problem(f"fe.tsv: {t['id']}: front end {r['fe']}")
    for i in fe:
        if i not in by_id:
            problem(f"fe.tsv: a row for a task not in the set: {i}")

    # -- B2: each rewritten input against its original
    not_run = []
    for t in tasks:
        r = fe.get(t["id"])
        if r is None:
            continue
        if r["fe"] == "not-run":
            if t["rewrite"] != "yes":
                problem(f"B2: {t['id']} not run, but needs no rewrite")
            not_run.append(f"{t['id']} ({r['reason']})")
            continue
        orig_path = os.path.join(bench, t["input"])
        new_path = os.path.join(out, "tasks", t["id"], os.path.basename(t["input"]))
        if not os.path.exists(new_path):
            problem(f"B2: {t['id']}: no prepared input")
            continue
        orig = open(orig_path, encoding="latin-1").read()
        new = open(new_path, encoding="latin-1").read()
        if t["rewrite"] == "yes":
            why = rewrite_ok(orig, new)
            if why:
                problem(f"B2: {t['id']}: {why}")
        elif new != orig:
            problem(f"B2: {t['id']}: the input was changed, but needs no rewrite")
        # -- compiled for SV-COMP's platform (sea's own clang for the rest)
        want = TARGETS[t["model"]] if t["rewrite"] == "yes" else "sea"
        if r["target"] != want:
            problem(f"B2: {t['id']}: target {r['target']}, not {want}")
        ll = os.path.join(out, "tasks", t["id"], "task.ll")
        if r["fe"] == "ok" and t["rewrite"] == "yes":
            m = re.search(r'^target triple = "([^"]*)"', open(ll, errors="replace").read()
                          if os.path.exists(ll) else "", re.M)
            if not m or m.group(1) != want:
                problem(f"B2: {t['id']}: task.ll is for {m.group(1) if m else 'no target'}, "
                        f"not {want}")
    print(f"BENCH set: {len(tasks)} tasks, front end "
          + ", ".join(f"{k} {sum(1 for t in tasks if fe.get(t['id'], {}).get('fe') == k)}"
                      for k in ("ok", "timeout", "error", "not-run"))
          + (f"; not run: {'; '.join(not_run)}" if not_run else ""))

    timed = runs(out, args.tag, tasks, solvers, fe, args.limit, args.mem_gb)

    if args.pick_repeat:
        for i in pick_repeat(tasks, timed, solvers, args.pick_repeat):
            print(i)
        return

    # -- the tasks only smt-bw decided
    bw_only = [t for t in tasks
               if timed.get((t["id"], "smt-bw"), {}).get("class") in SOLVED
               and not any(timed.get((t["id"], s), {}).get("class") in SOLVED
                           for s in solvers if s != "smt-bw")]
    if args.pick_confirm:
        for t in bw_only:
            print(t["id"])
        return

    if args.classes:
        with open(args.classes, "w") as f:
            for (i, s), r in sorted(timed.items()):
                f.write(f"{i}\t{s}\t{r['class']}\n")

    # -- B4: answers
    explained = {}
    if args.explained:
        for l in open(args.explained):
            if l.strip() and not l.startswith("#"):
                i, why = l.rstrip("\n").split("\t", 1)
                explained[i] = why
    disagree, sat_true, unsat_false, disch_false = [], {}, [], []
    for t in tasks:
        cls = {s: timed[(t["id"], s)]["class"] for s in solvers if (t["id"], s) in timed}
        definite = {c for c in cls.values() if c in SOLVED}
        deciders = ",".join(s for s, c in cls.items() if c in SOLVED)
        if len(definite) > 1:
            disagree.append(f"{t['id']} {cls}")
        if "sat" in definite and t["verdict"] == "true":
            why = []
            z3_sat = any(c == "sat" for s, c in cls.items() if s != "smt-bw")
            if z3_sat and any("Warning: unhandled instruction" in open(
                    os.path.join(out, r["log"]), errors="replace").read()
                    for r in (timed.get((t["id"], s)) for s in solvers)
                    if r and r["log"] != "-"):
                why.append("U")
            ll = os.path.join(out, "tasks", t["id"], "task.ll")
            if z3_sat and os.path.exists(ll) and \
                    symbolic_memops(open(ll, errors="replace").read()):
                why.append("M")
            if t["id"] in explained:
                why.append("listed")
            if why:
                sat_true[t["id"]] = "+".join(why)
            elif not z3_sat:
                problem(f"B4: {t['id']}: sat from smt-bw alone, but its verdict is true, "
                        f"with no explanation")
            else:
                problem(f"B4: {t['id']}: sat, but its verdict is true, with no explanation")
        if "unsat" in definite and t["verdict"] == "false":
            unsat_false.append(f"{t['id']} ({deciders})")
        if t["verdict"] == "false" and any(c == "discharged" for c in cls.values()):
            disch_false.append(t["id"])
    for d in disagree:
        problem(f"B4: the solvers disagree: {d}")
    cats = {}
    for c in sat_true.values():
        cats[c] = cats.get(c, 0) + 1
    print(f"BENCH answers: {len(disagree)} disagreements; {len(sat_true)} sat with verdict "
          f"true, explained {cats}; {len(unsat_false)} unsat and {len(disch_false)} discharged "
          f"with verdict false (the bound); {len(bw_only)} decided by smt-bw alone")
    for i, c in sorted(sat_true.items()):
        print(f"BENCH sat-true {c} {i}")
    for x in unsat_false:
        print(f"BENCH unsat-false {x}")
    for x in disch_false:
        print(f"BENCH discharged-false {x}")
    for t in bw_only:
        print(f"BENCH bw-only {t['id']} {timed[(t['id'], 'smt-bw')]['class']}")
    # -- every definite answer of every run, for the check across runs
    answers = {}

    def note(tag, rows):
        for (i, s), r in rows.items():
            if r["class"] in SOLVED:
                answers.setdefault(i, set()).add((r["class"], f"{tag}:{s}"))
    note(args.tag, timed)

    # -- B9: the tables
    groups = sorted({t["group"] for t in tasks})
    for g in groups + ["all"]:
        ts = [t for t in tasks if g == "all" or t["group"] == g]
        for s in solvers:
            counts = {c: 0 for c in CLASSES}
            for t in ts:
                r = timed.get((t["id"], s))
                if r and r["class"] in counts:
                    counts[r["class"]] += 1
                elif r:
                    problem(f"B3: {t['id']} {s}: no class {r['class']!r}")
            if sum(counts.values()) != len(ts):
                problem(f"B3: {g} {s}: the classes sum to {sum(counts.values())}, not {len(ts)}")
            print(f"BENCH table {g} {s}: {len(ts)} tasks; solved "
                  f"{counts['sat'] + counts['unsat']} (sat {counts['sat']}, unsat "
                  f"{counts['unsat']}); " + ", ".join(f"{c} {counts[c]}" for c in CLASSES[2:]))
        both = [t for t in ts if all(timed.get((t["id"], s), {}).get("class") in SOLVED
                                     for s in solvers)]
        if both:
            parts = []
            for s in solvers:
                xs = [num(timed[(t["id"], s)]["solve"]) for t in both]
                parts.append(f"{s} sum {sum(xs):.1f} median {statistics.median(xs):.2f}")
            print(f"BENCH times {g}: {len(both)} tasks all solved, BMC.solve s: "
                  + "; ".join(parts))
    for s in solvers:
        xs = [num(r["rss"]) for (i, s2), r in timed.items() if s2 == s and num(r["rss"])]
        if xs:
            print(f"BENCH memory {s}: peak MB median {statistics.median(xs) / 2**20:.0f} "
                  f"max {max(xs) / 2**20:.0f}")
    mf = os.path.join(out, f"{args.tag}-machine.txt")
    if os.path.exists(mf):
        busy = [l.strip() for l in open(mf) if l.startswith(("== ", "load:", "processes"))]
        print("BENCH machine: " + " | ".join(busy))

    # -- other runs
    if args.reference and not os.path.exists(os.path.join(args.reference, f"{args.tag}.tsv")):
        problem(f"reference: no run in {args.reference}")
    elif args.reference:
        ref = table(os.path.join(args.reference, f"{args.tag}.tsv"), RUN_COLUMNS)
        rfe = {r["id"]: r["fe"] for r in table(os.path.join(args.reference, "fe.tsv"), FE_COLUMNS)}
        same = 0
        for r in ref:
            key = (r["id"], r["solver"])
            if key in timed:
                a, b = classify(r, rfe.get(r["id"], "missing")), timed[key]["class"]
                if a in SOLVED and b in SOLVED:
                    if a != b:
                        problem(f"reference: {key}: {b} here, {a} in {args.reference}")
                    else:
                        same += 1
        print(f"BENCH reference: {same} answers equal to {args.reference}")
    if args.formulas:
        f_rows = runs(out, args.formulas, tasks, ["smt-bw"], fe, args.slow_limit, args.mem_gb)
        verdicts, no_file = {}, 0
        for (i, s), r in f_rows.items():
            if r["log"] == "-":
                continue
            enc = os.path.join(out, r["log"][:-len(".log")] + ".enc")
            if not os.path.exists(enc):
                no_file += 1
                if r["class"] in SOLVED:
                    problem(f"B6: {i}: answered {r['class']}, but checked no formula")
                continue
            for line in open(enc):
                v = line.split("\t", 1)[0].strip()
                if v:
                    verdicts[v] = verdicts.get(v, 0) + 1
                    if v == "DIFFERENT":
                        problem(f"B6: {i}: a formula DIFFERENT from Z3's encoding")
        note(args.formulas, f_rows)
        fc = {c: sum(1 for r in f_rows.values() if r["class"] == c) for c in CLASSES}
        print(f"BENCH formulas: {verdicts}; {no_file} runs with no file; runs "
              + ", ".join(f"{c} {n}" for c, n in fc.items() if n))
    if args.models:
        want = {i for (i, s), r in timed.items() if s == "smt-bw" and r["class"] == "sat"}
        m_tasks = [t for t in tasks if t["id"] in want]
        m_rows = runs(out, args.models, m_tasks, ["smt-bw"], fe, args.slow_limit, args.mem_gb)
        note(args.models, m_rows)
        bad = 0
        for (i, s), r in m_rows.items():
            text = open(os.path.join(out, r["log"]), errors="replace").read()
            # -- check-model reached Bitwuzla (--log=bw.opts)
            if not re.search(r"^Bitwuzla options: .*\bcheck-model=1\b", text, re.M):
                problem(f"B7: {i}: the log does not show check-model=1 given to Bitwuzla")
            if "model check failed" in text or r["class"] not in ("sat", "timeout"):
                bad += 1
                problem(f"B7: {i}: {r['class']} with check-model"
                        + (" (model check failed)" if "model check failed" in text else ""))
        print(f"BENCH models: {len(m_rows)} of {len(want)} sat tasks checked; "
              f"{sum(1 for r in m_rows.values() if r['class'] == 'sat')} sat, "
              f"{sum(1 for r in m_rows.values() if r['class'] == 'timeout')} timeout, {bad} bad")
    if args.repeat:
        pick = pick_repeat(tasks, timed, solvers, 50)
        r_tasks = [t for t in tasks if t["id"] in set(pick)]
        r_rows = runs(out, args.repeat, r_tasks, solvers, fe, args.limit, args.mem_gb)
        note(args.repeat, r_rows)
        diffs, flips = [], 0
        for key, r in r_rows.items():
            a = timed.get(key)
            if not a:
                continue
            sa, sb = a["class"] in SOLVED, r["class"] in SOLVED
            if sa and sb:
                x, y = num(a["solve"]), num(r["solve"])
                if x >= 1 and y >= 1:
                    diffs.append(abs(x - y) / max(x, y))
            elif sa != sb:
                flips += 1
                w = num((a if sa else r)["wall"])
                if w < 0.75 * args.limit:
                    problem(f"B8: {key}: solved in {w} s once, unsolved the other time")
        med = statistics.median(diffs) if diffs else 0
        if diffs and med > 0.10:
            problem(f"B8: median relative difference {med:.1%} over 10%")
        print(f"BENCH repeat: {len(r_tasks)} tasks, {len(diffs)} pairs of at least 1 s, "
              f"median relative difference {med:.1%}"
              + (f", max {max(diffs):.1%}" if diffs else "") + f"; {flips} solved only once")

    if args.confirm:
        c_rows = runs(out, args.confirm, bw_only, ["smt-z3"], fe, args.confirm_limit, args.mem_gb)
        note(args.confirm, c_rows)
        cc = {c: sum(1 for r in c_rows.values() if r["class"] == c) for c in CLASSES}
        print(f"BENCH confirm: {len(bw_only)} tasks decided by smt-bw alone, smt-z3 for "
              f"{args.confirm_limit:.0f} s: " + ", ".join(f"{c} {n}" for c, n in cc.items() if n))
    # -- every definite answer, across solvers and runs
    across = 0
    for i, got in sorted(answers.items()):
        if len({a for a, _ in got}) > 1:
            across += 1
            problem(f"the answers for {i} disagree across runs: {sorted(got)}")
    print(f"BENCH across runs: {sum(len(g) for g in answers.values())} definite answers on "
          f"{len(answers)} tasks; {across} tasks with both sat and unsat")

    for p in problems[:40]:
        print(f"BENCH PROBLEM {p}")
    if len(problems) > 40:
        print(f"BENCH PROBLEM ... and {len(problems) - 40} more")
    print("BENCH " + ("PASS" if not problems else f"FAIL ({len(problems)} problems)"))
    sys.exit(0 if not problems else 1)


if __name__ == "__main__":
    main()
