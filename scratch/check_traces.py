#!/usr/bin/env python3
"""Plan step 1.5: check counterexamples from smt-z3 and smt-bw end to end.

For every example in scratch/mwe/ whose "Expected:" line says sat, and for
each solver:
  1. `sea bpf --log=cex --cex=H` must answer sat and print a trace;
  2. the values the trace shows for the nondet calls (nd_*()) must equal the
     values in the harness H, call by call;
  3. `sea cex --run` compiles the program with H and runs it natively; it
     must print "__VERIFIER_error was executed".
A file with a "// Pending:" line may answer unknown with smt-bw (PENDING).
A file with a "// Known: no smt-bw counterexample values" line is a known
limitation (plan 1.7: no model values while an assertion has a quantifier):
smt-bw's row is KNOWN if its trace has no values at all and its harness does
not reach the error; if it has values, the row is checked as usual and says
the marker is out of date.
NO_RUN=1 skips the native runs (step 3 and the negative control), for the
coverage tree, whose instrumented runtime library does not link natively.
MEM_OPT=<option> (plan 2.1, e.g. --horn-bv2-widemem) adds a memory-model
option to every run and skips the memory checks below, which read the
default memory model's layout; steps 1-3 and the inc.c checks still run.
BW_OPTS="<options>" (plan 3.2, e.g. --horn-bw-opt=bv-solver=prop) adds
options to the smt-bw runs only, after the file's own flags. With
UNKNOWN_OK=1, an smt-bw run that answers unknown is counted (UNKNOWN), not a
failure: local search alone may not find a bug. Every sat answer is still
checked in full.
Also:
  - memory (plan 1.6), for examples without --horn-bv2-lambdas (in the
    lambda memory model a memory that is a lambda has no value with smt-bw,
    plan 1.7): every memory value in an smt-bw trace must be a store
    chain of numerals over a const-array, and with both solvers every load
    must show the value that the memory printed for its shadow.mem.load holds
    at the load's address (little-endian words of the const-array's width);
    a load after a shadow.mem.load that the check cannot read (a pointer or
    global operand) is a problem, not skipped. Memories are the registers of
    shadow.mem calls, memory PHIs, and shadow.mem.init (whose instruction the
    trace does not print, only its value). mem.c must have at least one such
    load and one memory with each solver, and a copy of its smt-bw trace with
    a load value changed, a stored cell changed, or a memory replaced by
    nondet, must fail these checks (negative controls);
  - inc.c has a single path to the error, so both solvers' traces must name
    the same blocks, and smt-bw's x must be 4294967295;
  - a negative control: inc.c's smt-bw harness with x changed to 5 must NOT
    reach the error (otherwise step 3 could not fail).

A "// Command:" line replaces `bpf` with its words (plan 3.8: bpf-inc and
its bound), as in run_mwe.sh.

Usage: python3 -I scratch/check_traces.py [OUTDIR]   (default: a temp dir)
Environment: SEAHORN_BUILDS (default ~/builds/seahorn), BUILD (default build).
Exits non-zero if any check fails.
"""
import os
import re
import subprocess
import sys
import tempfile

URA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MWE = os.path.join(URA, "scratch", "mwe")
BUILDS = os.environ.get("SEAHORN_BUILDS", os.path.expanduser("~/builds/seahorn"))
BIN = os.path.join(BUILDS, os.environ.get("BUILD", "build"), "run", "bin")
ENV = dict(os.environ, PATH=BIN + ":/opt/homebrew/opt/llvm@18/bin:" + os.environ["PATH"])
SOLVERS = ["smt-z3", "smt-bw"]
REACHED = "__VERIFIER_error was executed"
RAN = "Running executable counterexample"  # -- printed once the harness linked
NO_RUN = os.environ.get("NO_RUN") == "1"
# -- plan 2.1: a memory-model option (e.g. --horn-bv2-widemem) for every run
MEM_OPT = os.environ.get("MEM_OPT", "").split()
# -- plan 3.2: options for the smt-bw runs, and unknown counted, not failed.
# -- sea keeps only its last --log, so a --log in BW_OPTS joins --log=cex
BW_OPTS = os.environ.get("BW_OPTS", "").split()
BW_LOGS = [o.split("=", 1)[1] for o in BW_OPTS if o.startswith("--log=")]
BW_OPTS = [o for o in BW_OPTS if not o.startswith("--log=")]
UNKNOWN_OK = os.environ.get("UNKNOWN_OK") == "1"
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def run(cmd):
    p = subprocess.run(cmd, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True)
    return p.returncode, ANSI.sub("", p.stdout)


def trace_of(out):
    """(blocks, {fn: [values]}, [printed values]) from the text between Begin
    and End trace"""
    m = re.search(r"^Begin trace\s*$(.*?)^End trace\s*$", out, re.S | re.M)
    if not m:
        return None, None, None
    blocks, values, texts = [], {}, []
    lines = m.group(1).splitlines()
    for i, line in enumerate(lines):
        b = re.match(r"^([A-Za-z0-9_.$-]+): ?$", line)
        if b:
            blocks.append(b.group(1))
            continue
        c = re.match(r"^\s*%(\S+) = (?:tail )?call i(\d+) @(nd_\w+)\(\)", line)
        if c:
            reg, width, fn = c.group(1), int(c.group(2)), c.group(3)
            v = re.match(r"^\s*%" + re.escape(reg) + r" \((.*)\)\s*$",
                         lines[i + 1] if i + 1 < len(lines) else "")
            values.setdefault(fn, []).append(
                bv_value(v.group(1), width) if v else "missing")
            texts.append(v.group(1) if v else "missing")
    return blocks, values, texts


def bv_value(text, width):
    """The bits of a printed value such as 0xffffffff:bv(32), -1:bv(32) or
    0x-80000000:bv(32), as an unsigned number; None if it is not a numeral"""
    m = re.match(r"^(-?)(0x)?(-?)([0-9a-fA-F]+):bv\((\d+)\)$", text)
    if not m or int(m.group(5)) != width:
        return None
    n = int(m.group(4), 16 if m.group(2) else 10)
    if m.group(1) or m.group(3):
        n = -n
    return n % (1 << width)


NUM = re.compile(r"-?(?:0x)?-?[0-9a-fA-F]+:bv\((\d+)\)")


def parse_mem(text):
    """(element width, {index: value}, default) of a printed memory: a store
    chain over a const-array, all of numerals; None if it is not one"""
    pos = 0

    def num():
        nonlocal pos
        m = NUM.match(text, pos)
        if not m:
            raise ValueError(text[pos:])
        pos = m.end()
        w = int(m.group(1))
        v = bv_value(m.group(0), w)
        if v is None:
            raise ValueError(m.group(0))
        return v, w

    def lit(t):
        nonlocal pos
        if not text.startswith(t, pos):
            raise ValueError(text[pos:])
        pos += len(t)

    def arr():
        nonlocal pos
        if text.startswith("store(", pos):
            lit("store(")
            ew, cells, dflt = arr()
            lit(", ")
            i, _ = num()
            lit(", ")
            v, vw = num()
            lit(")")
            if vw != ew:
                raise ValueError("element width")
            cells = dict(cells)
            cells[i] = v  # -- the outer store wins
            return ew, cells, dflt
        lit("const-array(bv(")
        m = re.compile(r"\d+").match(text, pos)
        if not m:
            raise ValueError(text[pos:])
        pos = m.end()
        lit("), ")
        dflt, ew = num()
        lit(")")
        return ew, {}, dflt

    try:
        res = arr()
    except ValueError:
        return None
    return res if pos == len(text) else None


def read_mem(mem, addr, nbytes):
    """The little-endian value of nbytes at addr in a parsed memory"""
    ew, cells, dflt = mem
    wb = ew // 8
    val = 0
    for k in range(nbytes):
        a = addr + k
        word = cells.get(a - a % wb, dflt)
        val |= ((word >> (8 * (a % wb))) & 0xff) << (8 * k)
    return val


def mem_check(out):
    """(memory values, those that are not store chains of numerals, loads
    checked, problems with loads) of the trace in out"""
    m = re.search(r"^Begin trace\s*$(.*?)^End trace\s*$", out, re.S | re.M)
    lines = m.group(1).splitlines() if m else []
    scalars, mems, bad, problems, loads = {}, {}, [], [], 0
    # -- memories: registers of shadow.mem calls and of memory PHIs, and
    # -- values whose instruction is not printed (shadow.mem.init,
    # -- BmcImpl.hh:234-236)
    memregs = set()
    prev_def = None
    for line in lines:
        d = re.match(r"^\s*%([\w.$-]+) = (call i32 @shadow\.mem\.|phi i32 .*!shadow\.mem)", line)
        if d:
            memregs.add(d.group(1))
        defn = re.match(r"^\s*%([\w.$-]+) = ", line)
        if defn:
            prev_def = defn.group(1)
            continue
        v = re.match(r"^\s*%([\w.$-]+) (?!= )", line)
        if v and v.group(1) != prev_def:
            memregs.add(v.group(1))
    for line in lines:
        v = re.match(r"^\s*%([\w.$-]+) (?!= )(.*?)\s*$", line)
        if not v:
            continue
        reg, text = v.group(1), v.group(2)
        if reg in memregs:
            mems[reg] = parse_mem(text)
            if mems[reg] is None:
                bad.append(f"%{reg} {text}")
        elif text.startswith("(") and text.endswith(")"):
            scalars[reg] = text[1:-1]
    for i, line in enumerate(lines):
        u = re.match(r"^\s*call void @shadow\.mem\.load\(i32 \d+, i32 %([\w.$-]+),", line)
        if not u:
            continue
        nxt = next((x for x in lines[i + 1:i + 3]
                    if re.match(r"^\s*(%[\w.$-]+ = )?(load|call|tail call) ", x)), None)
        if nxt is None or not re.match(r"^\s*%[\w.$-]+ = load ", nxt):
            continue  # -- a call such as memhavoc reads the memory, not a load
        ld = re.match(r"^\s*%([\w.$-]+) = load i(\d+), ptr %([\w.$-]+)", nxt)
        if not ld:
            problems.append(f"load not checked: {nxt.strip()}")
            continue
        reg, width, ptr = ld.group(1), int(ld.group(2)), ld.group(3)
        mem = mems.get(u.group(1))
        addr = bv_value(scalars.get(ptr, ""), 64)
        got = bv_value(scalars.get(reg, ""), width)
        if mem is None or addr is None or got is None:
            problems.append(f"load %{reg}: memory, address or value not printed")
            continue
        loads += 1
        want = read_mem(mem, addr, width // 8)
        if want != got:
            problems.append(f"load %{reg} shows {got}, memory holds {want}")
    return len(mems), bad, loads, problems


def harness_values(path):
    """{fn: [values]} from a harness: each nd_ function reads a constant array"""
    text = open(path).read()
    arrays = {}
    for m in re.finditer(r"^@(\w+) = private constant \[(\d+) x i(\d+)\] (.*)$",
                         text, re.M):
        name, n, width, init = m.group(1), int(m.group(2)), int(m.group(3)), m.group(4)
        if init.strip() == "zeroinitializer":
            arrays[name] = [0] * n
        else:
            arrays[name] = [int(x) % (1 << width)
                            for x in re.findall(r"i\d+ (-?\d+)", init)]
    out = {}
    for m in re.finditer(r"^define i\d+ @(nd_\w+)\(\) \{(.*?)^\}", text, re.S | re.M):
        a = re.search(r"ptr @(\w+), i32 \d+\)", m.group(2))
        out[m.group(1)] = arrays.get(a.group(1)) if a else None
    return out


def flags_of(src):
    for line in open(src):
        if line.startswith("// Flags:"):
            return line[len("// Flags:"):].split()
    return []


def command_of(src):
    """(plan 3.8) the words of a "// Command:" line, which replace bpf"""
    for line in open(src):
        if line.startswith("// Command:"):
            return line[len("// Command:"):].split()
    return ["bpf"]


def main():
    outdir = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="traces-")
    os.makedirs(outdir, exist_ok=True)
    failures = 0
    rows = []
    blocks_of, texts_of, loads_of, mems_of = {}, {}, {}, {}
    for f in sorted(os.listdir(MWE)):
        src = os.path.join(MWE, f)
        if not f.endswith(".c") or "Expected: sat" not in open(src).read():
            continue
        name = f[:-2]
        pending = "\n// Pending:" in open(src).read()
        known = "\n// Known: no smt-bw counterexample values" in open(src).read()
        for solver in SOLVERS:
            harness = os.path.join(outdir, f"{name}.{solver}.ll")
            if os.path.exists(harness):
                os.remove(harness)  # -- never check a harness from an earlier run
            rc, out = run(["sea", *command_of(src), "-m64", "--bmc=opsem", *flags_of(src),
                           *MEM_OPT,
                           *(BW_OPTS if solver == "smt-bw" else []),
                           f"--horn-bmc-solver={solver}",
                           ":".join(["--log=cex"] + (BW_LOGS if solver == "smt-bw" else [])),
                           f"--cex={harness}", src])
            open(os.path.join(outdir, f"{name}.{solver}.log"), "w").write(out)
            answer = (re.findall(r"^(sat|unsat|unknown)$", out, re.M) or ["none"])[-1]
            blocks, tvalues, texts = trace_of(out)
            blocks_of[(name, solver)] = blocks
            texts_of[(name, solver)] = texts
            problems = []
            if rc != 0 or answer != "sat":
                problems.append(f"answer {answer} (rc {rc})")
            if blocks is None:
                problems.append("no trace")
            hvalues = harness_values(harness) if os.path.exists(harness) else None
            if hvalues is None:
                problems.append("no harness")
            elif tvalues != hvalues:
                problems.append(f"trace values {tvalues} != harness {hvalues}")
            # -- smt-bw's values are the unsigned numbers of the bits
            if solver == "smt-bw" and any("-" in t for t in texts or []):
                problems.append(f"a signed value in the trace: {texts}")
            # -- memory contents (plan 1.6); in the lambda memory model, a
            # -- memory that is a lambda has no value with smt-bw (plan 1.7)
            if "--horn-bv2-lambdas" not in flags_of(src) and not MEM_OPT:
                nmem, badmem, nloads, loadprobs = mem_check(out)
                loads_of[(name, solver)] = nloads
                mems_of[(name, solver)] = nmem
                if solver == "smt-bw" and badmem:
                    problems.append(f"memory not made of values: {badmem[:2]}")
                problems.extend(loadprobs)
            if solver == "smt-bw" and pending and answer == "unknown":
                rows.append((name, solver, answer, 0, 0, "no", "PENDING"))
                continue
            # -- plan 3.2: an unknown must leave no harness behind
            if solver == "smt-bw" and UNKNOWN_OK and rc == 0 and answer == "unknown":
                rows.append((name, solver, answer, 0, 0, "no",
                             "UNKNOWN" if hvalues is None else "FAIL: a harness after unknown"))
                failures += hvalues is not None
                continue
            no_values = (tvalues is not None and
                         all(v == "missing" for vs in tvalues.values() for v in vs))
            reached = False
            if hvalues is not None and not NO_RUN:
                rrc, rout = run(["sea", "cex", "-m64", "--run", "-g", src, harness])
                open(os.path.join(outdir, f"{name}.{solver}.run.log"), "w").write(rout)
                reached = RAN in rout and REACHED in rout
                if not reached:
                    problems.append("harness does not reach the error")
            nvalues = sum(len(v) for v in (hvalues or {}).values() if v)
            if nvalues == 0:
                problems.append("no nondet values to compare")
            if (solver == "smt-bw" and known and answer == "sat" and no_values
                    and not reached):
                rows.append((name, solver, answer, len(blocks or []), nvalues,
                             "not run" if NO_RUN else "no", "KNOWN (no values)"))
                continue
            if solver == "smt-bw" and known and not problems:
                problems.append("the Known: marker is out of date (it has values now)")
            failures += bool(problems)
            rows.append((name, solver, answer, len(blocks or []), nvalues,
                         "not run" if NO_RUN else "yes" if reached else "no",
                         "OK" if not problems else "FAIL: " + "; ".join(problems)))

    extra = []
    # -- the memory checks read the default memory model's layout; with
    # -- MEM_OPT (plan 2.1) they are skipped
    if MEM_OPT:
        print(f"(memory checks not run: MEM_OPT={' '.join(MEM_OPT)})")
        # -- the option took effect: pointers and memories are structs in
        # -- these models, never in the default one (review of plan 2.1)
        nst = []
        for solver in SOLVERS:
            log = os.path.join(outdir, f"mem.{solver}.log")
            nst.append(open(log).read().count("struct(") if os.path.exists(log) else 0)
        ok = all(n > 0 for n in nst)
        extra.append((f"struct values in mem.c's traces (the option took effect): "
                      f"smt-z3 {nst[0]}, smt-bw {nst[1]}", "OK" if ok else "FAIL"))
        failures += not ok
    else:
        # -- the load check ran on mem.c with both solvers (it cannot pass vacuously)
        nl = [loads_of.get(("mem", s), 0) for s in SOLVERS]
        nm = [mems_of.get(("mem", s), 0) for s in SOLVERS]
        ok = all(n >= 1 for n in nl + nm)
        extra.append((f"mem.c loads checked against the printed memory: "
                      f"smt-z3 {nl[0]} loads, {nm[0]} memories; smt-bw {nl[1]} loads, "
                      f"{nm[1]} memories", "OK" if ok else "FAIL"))
        failures += not ok
        # -- negative controls: doctored copies of mem.c's smt-bw trace must fail
        memlog = os.path.join(outdir, "mem.smt-bw.log")
        if os.path.exists(memlog):
            out = open(memlog).read()
            lines = out.splitlines(keepends=True)
            bad_load = bad_mem = None
            for k, line in enumerate(lines):
                ld = re.match(r"^\s*%([\w.$-]+) = load i(\d+), ", line)
                if ld and bad_load is None and k + 1 < len(lines):
                    v = re.match(r"^(\s*%" + re.escape(ld.group(1)) + r" \()(.*)(\)\s*)$",
                                 lines[k + 1], re.S)
                    w = int(ld.group(2))
                    n = bv_value(v.group(2), w) if v else None
                    if n is not None:
                        doctored = list(lines)
                        doctored[k + 1] = f"{v.group(1)}{(n + 1) % (1 << w)}:bv({w}){v.group(3)}"
                        bad_load = "".join(doctored)
                d = re.match(r"^\s*%([\w.$-]+) = call i32 @shadow\.mem\.", line)
                if d and bad_mem is None:
                    for j in range(k + 1, min(k + 3, len(lines))):
                        if re.match(r"^\s*%" + re.escape(d.group(1)) + r" (?!= )", lines[j]):
                            doctored = list(lines)
                            doctored[j] = re.sub(r"^(\s*%\S+ ).*", r"\1nondet", lines[j])
                            bad_mem = "".join(doctored)
                            break
            # -- a stored cell: in the memory the first load reads, change the
            # -- byte it reads in the store at its word
            bad_cell = None
            lu = re.search(r"call void @shadow\.mem\.load\(i32 \d+, i32 %([\w.$-]+),"
                           r".*\n\s*%[\w.$-]+ = load i\d+, ptr %([\w.$-]+)", out)
            ptrv = (re.search(r"^\s*%" + re.escape(lu.group(2)) + r" \((.*)\)\s*$", out, re.M)
                    if lu else None)
            addr = bv_value(ptrv.group(1), 64) if ptrv else None
            mline = (re.search(r"^\s*%" + re.escape(lu.group(1)) + r" (?!= )(.*)$", out, re.M)
                     if lu else None)
            mem = parse_mem(mline.group(1).strip()) if mline else None
            if addr is not None and mem is not None:
                wb = mem[0] // 8
                word = addr - addr % wb
                text = mline.group(1)
                for st in re.finditer(r", (" + NUM.pattern + r"), (" + NUM.pattern + r")\)", text):
                    idx = bv_value(st.group(1), int(st.group(2)))
                    if idx != word:
                        continue
                    w = int(st.group(4))
                    val = bv_value(st.group(3), w)
                    if val is None:
                        break
                    new = (val + (1 << (8 * (addr % wb)))) % (1 << w)
                    text = text[:st.start(3)] + f"{new}:bv({w})" + text[st.end(3):]
                    bad_cell = out[:mline.start(1)] + text + out[mline.end(1):]
                    break
            ok_load = bad_load is not None and bool(mem_check(bad_load)[3])
            ok_cell = bad_cell is not None and bool(mem_check(bad_cell)[3])
            ok_mem = bad_mem is not None and bool(mem_check(bad_mem)[1])
            extra.append(("negative control: a changed load value fails the load check",
                          "OK" if ok_load else "FAIL"))
            extra.append(("negative control: a changed stored cell fails the load check",
                          "OK" if ok_cell else "FAIL"))
            extra.append(("negative control: a nondet memory fails the memory check",
                          "OK" if ok_mem else "FAIL"))
            failures += (not ok_load) + (not ok_cell) + (not ok_mem)
        else:
            extra.append(("negative controls of the memory checks", "FAIL: no mem.c smt-bw log"))
            failures += 1
    # -- inc.c: one path, so the same blocks; and x = 2^32 - 1
    zb, bb = blocks_of.get(("inc", "smt-z3")), blocks_of.get(("inc", "smt-bw"))
    same = zb is not None and zb == bb
    extra.append(("inc.c blocks smt-bw = smt-z3", "OK" if same else f"FAIL: {zb} vs {bb}"))
    failures += not same
    hb = os.path.join(outdir, "inc.smt-bw.ll")
    hv = harness_values(hb) if os.path.exists(hb) else {}
    xt = texts_of.get(("inc", "smt-bw"))
    ok = hv.get("nd_uint") == [4294967295] and xt in (["0xffffffff:bv(32)"],
                                                     ["4294967295:bv(32)"])
    extra.append(("inc.c smt-bw x = 4294967295 (trace and harness)",
                  "OK" if ok else f"FAIL: trace {xt}, harness {hv}"))
    failures += not ok
    # -- for information: the other examples have several paths to the error
    for n in sorted({k[0] for k in blocks_of} - {"inc"}):
        zb, bb = blocks_of.get((n, "smt-z3")), blocks_of.get((n, "smt-bw"))
        if zb and bb:
            print(f"(info) {n}.c blocks smt-bw = smt-z3: {'yes' if zb == bb else 'no'}")

    # -- negative control: a wrong value must not reach the error, in a run that
    # -- did happen (a harness that fails to link reaches nothing either)
    if NO_RUN:
        extra.append(("negative control", "not run (NO_RUN=1)"))
    elif os.path.exists(hb):
        bad = os.path.join(outdir, "inc.smt-bw.x5.ll")
        text = open(hb).read()
        changed = re.sub(r"\[1 x i32\] \[i32 -1\]", "[1 x i32] [i32 5]", text)
        open(bad, "w").write(changed)
        _, rout = run(["sea", "cex", "-m64", "--run", "-g",
                       os.path.join(MWE, "inc.c"), bad])
        ok = changed != text and RAN in rout and REACHED not in rout
        extra.append(("negative control (inc.c, x = 5) does not reach the error",
                      "OK" if ok else "FAIL"))
        failures += not ok
    else:
        extra.append(("negative control", "FAIL: no smt-bw harness"))
        failures += 1

    print(f"{'example':10} {'solver':7} {'answer':7} {'blocks':>6} {'values':>6} "
          f"{'reaches error':13} result")
    for r in rows:
        print(f"{r[0]:10} {r[1]:7} {r[2]:7} {r[3]:6} {r[4]:6} {r[5]:13} {r[6]}")
    for name, res in extra:
        print(f"{name}: {res}")
    n_ok = sum(r[6] == "OK" for r in rows)
    n_pending = sum(r[6] == "PENDING" for r in rows)
    n_known = sum(r[6].startswith("KNOWN") for r in rows)
    n_unknown = sum(r[6] == "UNKNOWN" for r in rows)
    if BW_OPTS:
        print(f"(smt-bw runs with {' '.join(BW_OPTS)}, logs {BW_LOGS})")
    print(f"TRACES: {n_ok}/{len(rows)} counterexamples OK, {n_pending} pending, "
          f"{n_known} known limitation (no smt-bw values), "
          f"{f'{n_unknown} unknown (counted), ' if UNKNOWN_OK else ''}"
          f"{sum(e[1] == 'OK' for e in extra)}/{len(extra)} extra checks OK"
          f"{' (native runs skipped)' if NO_RUN else ''}; output in {outdir}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
