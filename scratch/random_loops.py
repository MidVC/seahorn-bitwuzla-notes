#!/usr/bin/env python3
"""Plan step 3.8 (criterion I3): random C programs with one loop, checked
by incremental BMC against the truth from native runs.

Each program reads one or two uint8_t inputs (nd_uint8()), declares a few
locals (and, in some programs, two arrays), then runs one loop
`for (uint32_t i = 0; i < n; i++)` whose trip count n is an input
expression taken modulo 8, so at most 7 by construction. The body updates
the locals and arrays with random_programs.py's expressions, which read i
too; the one sassert is after the loop or (in about a third of the
programs) inside it. The truth, "is the error reachable?", comes from
compiling the same file natively (UBSan, no recovery) and running it on
every input (at most 65,536): no SMT solver is involved.

For each program and each solver (smt-z3, smt-bw), one run of
  sea bpf-inc -m64 -O0|-O3 --bmc=opsem --horn-bmc-inc-bound=16
      --horn-bmc-solver-timeout=CHECK_S --horn-bmc-inc-check=FILE
      --log=cex --cex=HARNESS
(odd-numbered programs add --horn-bmc-inc-mode=assume; CHECK_S, default
20, limits each check, so that a hard bound ends in unknown, with its
INC-END line, before the run is killed after TIMEOUT). Pass:
  - 0 answers that differ from the truth (unknown is counted, never a
    pass); unknown (or a time-out) on at most UNKNOWN_MAX_PCT (default 5)
    percent of each solver's runs;
  - every sat answer's harness, built and run natively by `sea cex`,
    reaches the error;
  - 0 INC-DIFF lines in the check files (each bound's incremental answer
    against a fresh engine's), and every run's check file ends with
    INC-END and the printed answer;
  - at least LOOP_MIN_PCT (default 40) percent of the programs still have
    a loop head at BMC time (otherwise the check says little): some run's
    stderr names "the loop head".
A run killed after TIMEOUT counts as unknown (it has no INC-END line).
Reported, not judged: the time per bound, incremental against restarted
(from the check files), and how often `sea bpf --bound=16` (smt-bw) gives
the same answer.

Usage: python3 -I scratch/random_loops.py N SEED OUTDIR
Environment: SEAHORN_BUILDS, BUILD (default build), JOBS (default 3),
TIMEOUT (seconds per sea run, default 120), SOLVERS (default "smt-z3
smt-bw"), NO_BPF=1 (no sea bpf comparison).
Writes OUTDIR/progs/pNNNN.c, OUTDIR/runs/*, OUTDIR/results.tsv and prints a
summary; exits non-zero if any check fails.
"""
import concurrent.futures
import os
import random
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import random_programs as rp  # noqa: E402

JOBS = int(os.environ.get("JOBS", "3"))
TIMEOUT = int(os.environ.get("TIMEOUT", "120"))
CHECK_S = int(os.environ.get("CHECK_S", "20"))
SOLVERS = os.environ.get("SOLVERS", "smt-z3 smt-bw").split()
UNKNOWN_MAX_PCT = float(os.environ.get("UNKNOWN_MAX_PCT", "5"))
LOOP_MIN_PCT = float(os.environ.get("LOOP_MIN_PCT", "40"))
BPF = os.environ.get("NO_BPF") != "1"
BOUND = 16
INC_LINE = re.compile(r"^INC (\d+) (\S+) (\S+) (\d+) (\d+)$", re.M)
INC_END = re.compile(r"^INC-END (\S+) (\d+) (complete|bounded)$", re.M)


def program_text(g, r, cfg, tag, k_expr):
    """(text(K), E): the program with its final sassert(E != K)"""
    reads = "  uint8_t a = nd_uint8();\n" + \
        ("  uint8_t b = nd_uint8();\n" if cfg["inputs"] == 2 else "")
    pre = ""
    if cfg["assume"]:
        g.arrays = False
        pre = f"  assume({g.cond(0)});\n"
        g.arrays = cfg["arrays"]
    out = ""
    if cfg["arrays"]:
        w = [r.randrange(1 << 32) for _ in range(4)]
        b = [r.randrange(256) for _ in range(8)]
        out += "  uint32_t m32[4] = {" + ", ".join(f"{x}u" for x in w) + "};\n"
        out += "  uint8_t m8[8] = {" + ", ".join(f"{x}u" for x in b) + "};\n"
    for _ in range(r.randint(1, 3)):
        out += g.declare("  ")
    # -- the trip count: an expression over the inputs, modulo 8
    saved, g.arrays = g.arrays, False
    n = g.expr("u8", 1)
    g.arrays = saved
    out += f"  uint32_t n = ((uint32_t)({n})) % 8u;\n"
    out += "  for (uint32_t i = 0; i < n; i++) {\n"
    g.vars.append(("i", "u32"))
    body = ""
    for _ in range(r.randint(1, 3)):
        if r.random() < 0.3:
            body += f"    if ({g.cond(1)}) {{\n" + g.assign("      ") + \
                "    } else {\n" + g.assign("      ") + "    }\n"
        else:
            body += g.assign("    ")
    if not cfg["inside"]:
        g.vars.pop()  # -- i is out of scope after the loop
    t = r.choice(list(rp.TYPES))
    c, w, _ = rp.TYPES[t]
    p = "uint64_t" if w == 64 else "uint32_t"
    locs = [v for v in g.vars if v[0].startswith("v")] or g.vars
    v = locs[min(len(locs) - 1, int(len(locs) * (1 - r.random() ** 2)))][0]
    op = r.choice(["+", "^", "-", "*"])
    e = f"(({c})(({p})({v}) {op} ({p})({g.expr(t, 1)})))"
    suffix = "ll" if w == 64 else ""

    def text(k):
        check = f"sassert(PROBE({e}) != (({c}){k}u{suffix}));\n"
        prog = reads + pre + out + body
        if cfg["inside"]:
            prog += "    " + check + "  }\n"
        else:
            prog += "  }\n  " + check
        return (rp.HEADER % {"tag": tag} + "\nint main(void) {\n" + prog +
                "  return 0;\n}\n" +
                rp.DRIVER % {"binputs": 256 if cfg["inputs"] == 2 else 1,
                             "stride": max(1, (256 ** cfg["inputs"]) // 64)})
    return text, w


def make(i, seed, outdir):
    """Write program i; (path, config, truth, witness) or an error in place
    of the truth"""
    r = random.Random(f"loops-{seed}-{i}")
    cfg = {"opt": r.choice(["-O0", "-O3", "-O3"]), "inputs": r.choice([1, 2]),
           "arrays": r.random() < 0.4, "assume": r.random() < 0.2,
           "inside": r.random() < 0.3, "assume_mode": i % 2 == 1}
    tag = f"seed {seed}, loop program {i}: " + \
        ", ".join(f"{k}={v}" for k, v in cfg.items())
    src = os.path.join(outdir, "progs", f"p{i:04d}.c")
    work = os.path.join(outdir, "native")
    for attempt in range(8):
        r = random.Random(f"loops-{seed}-{i}-{attempt}")
        g = rp.Gen(r, cfg["inputs"], cfg["arrays"])
        text, w = program_text(g, r, cfg, tag, None)
        open(src, "w").write(text(0))
        ok, out = rp.native(src, "sample", work)
        if not ok:
            return src, cfg, "GEN-UB", out
        cm = rp.COUNTS.search(out)
        if int(cm.group(1)) > 0 and int(cm.group(3)) >= 2:
            break
    values = [int(x) for x in re.findall(r"^V (\d+)$", out, re.M)]
    gaps = [int(x) for x in re.findall(r"^G (\d+)$", out, re.M) if int(x) < (1 << w)]
    roll = r.random()
    if roll < 0.45 and values:
        k = r.choice(values)
    elif roll < 0.7 and gaps:
        k = r.choice(gaps)
    elif values:
        k = (r.choice(values) + r.choice([1, -1, 2, 3, 0x80])) % (1 << w)
    else:
        k = r.randrange(1 << min(w, 16))
    open(src, "w").write(text(k))
    ok, out = rp.native(src, "check", work)
    if not ok:
        return src, cfg, "GEN-UB", out
    m = re.search(r"^(REACHABLE \d+ \d+|UNREACHABLE)$", out, re.M)
    if not m:
        return src, cfg, "ORACLE-ERROR", out
    return src, cfg, ("sat" if m.group(1).startswith("REACHABLE") else "unsat"), m.group(1)


def solve(src, cfg, solver, outdir):
    name = os.path.basename(src)[:-2]
    runs = os.path.join(outdir, "runs")
    harness = os.path.join(runs, f"{name}.{solver}.ll")
    check = os.path.join(runs, f"{name}.{solver}.check")
    for f in (harness, check):
        if os.path.exists(f):
            os.remove(f)
    cmd = ["sea", "bpf-inc", "-m64", cfg["opt"], "--bmc=opsem",
           f"--horn-bmc-solver={solver}", f"--horn-bmc-inc-bound={BOUND}",
           f"--horn-bmc-solver-timeout={CHECK_S}",
           f"--horn-bmc-inc-check={check}", "--log=cex", f"--cex={harness}"]
    if cfg["assume_mode"]:
        cmd.append("--horn-bmc-inc-mode=assume")
    with tempfile.TemporaryDirectory() as tmp:
        rc, out = rp.run(cmd + [src], timeout=TIMEOUT, cwd=tmp)
    open(os.path.join(runs, f"{name}.{solver}.log"), "w").write(out)
    answer = "timeout" if rc == "TIMEOUT" else \
        (re.findall(r"^(sat|unsat|unknown)$", out, re.M) or ["none"])[-1]
    if answer == "none" and rc == 0 and "no assertion was found" in out:
        answer = "discharged"
    inc = re.findall(r"^incremental BMC: (.*)$", out, re.M)
    text = open(check).read() if os.path.exists(check) else ""
    res = {"answer": answer, "rc": rc, "inc": inc[-1] if inc else "",
           "loop": any("the loop head" in x for x in inc),
           "bounds": INC_LINE.findall(text), "end": INC_END.findall(text),
           "diff": text.count("INC-DIFF"), "reached": "",
           "refused": "--horn-bmc-inc-bound:" in out}
    if answer == "sat":
        if os.path.exists(harness):
            exe = os.path.join(runs, f"{name}.{solver}.exe")
            if os.path.exists(exe):
                os.remove(exe)
            with tempfile.TemporaryDirectory() as tmp:
                rrc, rout = rp.run(["sea", "cex", "-m64", "--run", "-g", "-o", exe,
                                    src, harness], timeout=TIMEOUT, cwd=tmp, env=rp.CEX_ENV)
            open(os.path.join(runs, f"{name}.{solver}.run.log"), "w").write(rout)
            res["reached"] = "yes" if rp.RAN in rout and rp.REACHED in rout else "no"
        else:
            res["reached"] = "no harness"
    return res


def bpf(src, cfg, outdir):
    """sea bpf --bound=16 with smt-bw: its answer"""
    name = os.path.basename(src)[:-2]
    cmd = ["sea", "bpf", "-m64", cfg["opt"], "--bmc=opsem", "--horn-bmc-solver=smt-bw",
           f"--bound={BOUND}"]
    with tempfile.TemporaryDirectory() as tmp:
        rc, out = rp.run(cmd + [src], timeout=TIMEOUT, cwd=tmp)
    open(os.path.join(outdir, "runs", f"{name}.bpf.log"), "w").write(out)
    if rc == "TIMEOUT":
        return "timeout"
    return (re.findall(r"^(sat|unsat|unknown)$", out, re.M) or ["none"])[-1]


def one(i, seed, outdir):
    src, cfg, truth, witness = make(i, seed, outdir)
    if truth in ("GEN-UB", "ORACLE-ERROR"):
        return i, src, cfg, truth, witness, {}, None
    results = {s: solve(src, cfg, s, outdir) for s in SOLVERS}
    b = bpf(src, cfg, outdir) if BPF else None
    return i, src, cfg, truth, witness, results, b


def main():
    if len(sys.argv) != 4:
        print(__doc__)
        return 2
    n, seed, outdir = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    for d in ("progs", "runs", "native"):
        os.makedirs(os.path.join(outdir, d), exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(JOBS) as ex:
        rows = sorted(ex.map(lambda i: one(i, seed, outdir), range(n)))
    problems = []
    stats = {s: {"runs": 0, "unknown": 0, "sat": 0, "unsat": 0, "wrong": 0,
                 "reached": 0, "diff": 0, "complete": 0, "bounded": 0,
                 "refused": 0, "discharged": 0} for s in SOLVERS}
    gen_bad, loops, programs = 0, 0, 0
    inc_ms, re_ms, bounds = 0, 0, 0
    bpf_same, bpf_total = 0, 0
    tsv = ["program\tconfig\ttruth\t" + "\t".join(f"{s}\t{s} inc" for s in SOLVERS) + "\tbpf"]
    for i, src, cfg, truth, witness, results, b in rows:
        name = os.path.basename(src)
        if truth in ("GEN-UB", "ORACLE-ERROR"):
            gen_bad += 1
            tsv.append(f"{name}\t{cfg}\t{truth}")
            continue
        programs += 1
        loops += any(r["loop"] for r in results.values())
        for s, r in results.items():
            st = stats[s]
            st["runs"] += 1
            a = r["answer"]
            if a == "discharged":
                st["discharged"] += 1
                if truth == "sat":
                    st["wrong"] += 1
                    problems.append(f"{name} {s}: the front end discharged a reachable error")
                continue
            if a in ("sat", "unsat"):
                st[a] += 1
                if a != truth:
                    st["wrong"] += 1
                    problems.append(f"{name} {s}: {a}, truth {truth}")
            else:
                st["unknown"] += 1
            st["refused"] += r["refused"]
            if a == "sat":
                if r["reached"] == "yes":
                    st["reached"] += 1
                else:
                    problems.append(f"{name} {s}: sat, harness {r['reached'] or 'not run'}")
            if r["diff"]:
                st["diff"] += r["diff"]
                problems.append(f"{name} {s}: {r['diff']} INC-DIFF line(s)")
            if not r["end"]:
                if a != "timeout":
                    problems.append(f"{name} {s}: no INC-END line (answer {a})")
            elif r["end"][-1][0] != a:
                problems.append(f"{name} {s}: INC-END {r['end'][-1][0]}, printed {a}")
            elif a == "unsat":
                st[r["end"][-1][2]] += 1
            for (_, x, y, ms1, ms2) in r["bounds"]:
                if int(_) > 0:
                    inc_ms += int(ms1)
                    re_ms += int(ms2)
                    bounds += 1
        if b is not None:
            bpf_total += 1
            bpf_same += b == truth
        tsv.append(f"{name}\t{cfg}\t{truth}\t" +
                   "\t".join(f"{r['answer']}\t{r['inc']}" for r in results.values()) +
                   f"\t{b}")
    open(os.path.join(outdir, "results.tsv"), "w").write("\n".join(tsv) + "\n")
    print(f"LOOPS {programs} programs (seed {seed}), {gen_bad} not used (GEN-UB or "
          f"ORACLE-ERROR)")
    for s, st in stats.items():
        pct = 100.0 * st["unknown"] / max(1, st["runs"])
        print(f"LOOPS {s}: {st['runs']} runs: {st['sat']} sat, {st['unsat']} unsat "
              f"({st['complete']} complete, {st['bounded']} bounded), {st['unknown']} "
              f"unknown ({pct:.1f}%; {st['refused']} refused), {st['discharged']} "
              f"discharged by the front end; {st['wrong']} wrong; "
              f"{st['reached']}/{st['sat']} harnesses reach the error; "
              f"{st['diff']} INC-DIFF")
        if pct > UNKNOWN_MAX_PCT:
            problems.append(f"{s}: {pct:.1f}% unknown, over {UNKNOWN_MAX_PCT}%")
    loop_pct = 100.0 * loops / max(1, programs)
    print(f"LOOPS {loops}/{programs} programs ({loop_pct:.1f}%) keep a loop head at BMC time")
    if loop_pct < LOOP_MIN_PCT:
        problems.append(f"only {loop_pct:.1f}% of the programs keep a loop head "
                        f"(at least {LOOP_MIN_PCT}%)")
    if bounds:
        print(f"LOOPS time over {bounds} bounds >= 1: incremental {inc_ms} ms, "
              f"restarted {re_ms} ms (reported, not judged)")
    if bpf_total:
        print(f"LOOPS sea bpf --bound={BOUND} (smt-bw) gives the truth on "
              f"{bpf_same}/{bpf_total} programs (reported, not judged)")
    if programs == 0:
        problems.append("no programs")
    for p in problems[:50]:
        print("PROBLEM", p)
    print("RANDOM LOOPS", "PASS" if not problems else f"FAIL ({len(problems)} problems)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
