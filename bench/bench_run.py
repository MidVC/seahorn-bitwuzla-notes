"""Runs plan 4.1's benchmark set (bench_manifest.py) through SeaHorn's mono
BMC with several solvers. Judged by bench_check.py.

Usage:
  python3 -I scratch/bench_run.py prepare MANIFEST OUT [--ids FILE] [--jobs N]
  python3 -I scratch/bench_run.py solve MANIFEST OUT [--ids FILE] [--jobs N]
      [--tag TAG] [--limit S] [--mem-gb G] [--solvers A,B,...]
      [--seahorn-opt OPT ...]

prepare: for each task (all, or those listed in --ids), checks the task file
  and input against the manifest's SHA-256 (any mismatch stops everything),
  writes OUT/tasks/ID/ with the input (reach_error's body replaced by a call
  to __VERIFIER_error when the manifest says rewrite=yes) and runs the front
  end once. An SV-COMP input (rewrite=yes) is compiled for SV-COMP's
  platform, i386 or x86_64 Linux (TARGETS), with sea's own clang flags
  (CLANG_FLAGS), then given to sea as bitcode; compiled for this Mac's
  targets instead, constructs such as AWS's asm barrier come out in forms
  SeaHorn does not model (plan 4.1's fresh review). Others (p0046) go
  through sea's clang, for this machine:
    [clang CLANG_FLAGS -target T -o input.bc INPUT]
    sea bnd-fe -mMODEL --inline --ignore-define-verifier-fns --bound=50
      [FLAGS] -o OUT/tasks/ID/task.bc input.bc|INPUT
  (300 s of wall-clock time each), and task.ll, its text (llvm-dis). One row
  per task in OUT/fe.tsv: fe is ok, timeout, error or not-run (the rewrite
  refused the file), with the time, the target and the reason. Default 4
  jobs: the front end is not timed for the study.
solve: for each prepared task and each solver, runs
    seahorn SEAHORN_ARGS OUT/tasks/ID/task.bc --horn-bmc-solver=S
      --horn-stats [OPT ...]
  with SEAHORN_ARGS the command `sea bpf --bmc=opsem` builds. Each run gets
  --limit s of wall-clock time (default 120) and --mem-gb GB of resident
  memory (default 12, polled every 0.5 s); past either, its process group is
  killed. A task's solvers run back to back, their order rotating with the
  task's index in the manifest. Default 1 job (timed runs alone: plan 4.1's
  noise probe). In an OPT, @ENC becomes the run's own file
  OUT/runs/TAG/ID.S.enc (give it as --seahorn-opt=--horn-bw-check-encoding=@ENC,
  with "=", since OPT starts with "--"). Rows go to
  OUT/TAG.tsv (default tag "timed"), logs to OUT/runs/TAG/; a run already in
  OUT/TAG.tsv is not run again (so an interrupted run can continue). The
  machine's state is appended to OUT/TAG-machine.txt before and after.
  OUT/TAG-settings.txt (prepare-settings.txt) records the settings; a later
  call with other settings is refused, so a resumed run cannot mix them.
  On SIGTERM, SIGHUP or SIGINT every running seahorn is killed with its
  process group, then the script exits.

The rows hold what was seen, not a verdict: bench_check.py classifies them.
Each run's row also has the machine's 1-minute load average at its start.
"""
import argparse
import concurrent.futures as cf
import hashlib
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time

BUILDS = os.environ.get("SEAHORN_BUILDS", os.path.expanduser("~/builds/seahorn"))
BIN = os.path.join(BUILDS, "build", "run", "bin")
LLVM_BIN = os.environ.get("LLVM_BIN", "/opt/homebrew/opt/llvm@18/bin")
LLVM_DIS = os.path.join(LLVM_BIN, "llvm-dis")
CLANG = os.path.join(LLVM_BIN, "clang-18")
# -- the flags sea's clang step gives (py/sea/commands.py, Clang.run), without
# -- -m, -arch and --sysroot; bench_controls.py checks them against sea's own
CLANG_FLAGS = ["-c", "-emit-llvm", "-D__SEAHORN__", "-fdeclspec", "-O1", "-Xclang",
               "-disable-llvm-optzns", "-fgnu89-inline"]
INCLUDE = os.path.join(BUILDS, "build", "run", "include")
# -- SV-COMP's platform for each data model
TARGETS = {"32": "i386-pc-linux-gnu", "64": "x86_64-pc-linux-gnu"}
BOUND = 50
FE_LIMIT = 300
# -- the seahorn command of `sea bpf --bmc=opsem` (py/sea/commands.py), before
# -- the bitcode; bench_controls.py checks it against sea's own
SEAHORN_ARGS = ["--horn-bmc", "--horn-bv2", "--log=opsem", "--lower-gv-init-struct=false",
                "--horn-shadow-mem-alloc-is-def", "--keep-shadows=true", "--sea-dsa=ci",
                "--horn-solve", "-horn-inter-proc", "-horn-sem-lvl=mem", "--horn-step=large"]
SOLVERS = ["smt-bw", "smt-z3", "z3"]
DECL = "extern void __VERIFIER_error(void) __attribute__((noreturn));\n"
REPL = "void reach_error() { __VERIFIER_error(); }"
FE_COLUMNS = ["id", "fe", "wall", "rc", "sha_input", "target", "reason"]
RUN_COLUMNS = ["id", "solver", "order", "killed", "rc", "answers", "discharged", "wall",
               "bmc", "solve", "dag", "rss", "log", "load"]
DEFINITION = re.compile(r"\bvoid\s+reach_error\s*\(\s*(?:void)?\s*\)\s*\{")


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def read_manifest(path):
    tasks = []
    with open(path) as f:
        lines = [l.rstrip("\n") for l in f if not l.startswith("#")]
    head = lines[0].split("\t")
    for l in lines[1:]:
        tasks.append(dict(zip(head, l.split("\t"))))
    return tasks


def code_only(text):
    """text with every comment and string or character literal turned into
    spaces (newlines kept), so positions stay the same"""
    out, k, n = list(text), 0, len(text)
    while k < n:
        two = text[k:k + 2]
        if two in ("//", "/*"):
            end = text.find("\n" if two == "//" else "*/", k + 2)
            end = n if end < 0 else (end if two == "//" else end + 2)
        elif text[k] in "\"'":
            end = k + 1
            while end < n and text[end] != text[k] and text[end] != "\n":
                end += 2 if text[end] == "\\" else 1
            end = min(end + 1, n)
        else:
            k += 1
            continue
        for j in range(k, end):
            if out[j] != "\n":
                out[j] = " "
        k = end
    return "".join(out)


def rewrite_reach_error(text):
    """(new text, "") with the one definition of reach_error replaced by REPL
    and DECL added at the top, or (None, why). Comments and literals are
    ignored: a definition in a comment does not count, and a brace in one
    does not end the body"""
    code = code_only(text)
    starts = [m.start() for m in DEFINITION.finditer(code)]
    if len(starts) != 1:
        return None, f"{len(starts)} definitions of reach_error"
    depth, k = 0, code.index("{", starts[0])
    while k < len(code):
        if code[k] == "{":
            depth += 1
        elif code[k] == "}":
            depth -= 1
            if depth == 0:
                break
        k += 1
    if depth != 0:
        return None, "reach_error's body does not end"
    return DECL + text[:starts[0]] + REPL + text[k + 1:], ""


def run_limited(cmd, cwd, limit, mem_bytes, log):
    """Runs cmd in its own process group with stdout and stderr to log.
    Returns (killed: "" | "time" | "mem", rc, wall, peak rss in bytes)"""
    with open(log, "w") as out:
        t0 = time.monotonic()
        p = subprocess.Popen(cmd, cwd=cwd, stdout=out, stderr=subprocess.STDOUT,
                             start_new_session=True,
                             env=dict(os.environ, PATH=BIN + ":" + os.environ["PATH"]))
        ACTIVE.add(p.pid)
        killed = ""
        while True:
            pid, status, ru = os.wait4(p.pid, os.WNOHANG)
            if pid:
                break
            if time.monotonic() - t0 > limit:
                killed = "time"
            elif mem_bytes and group_rss(p.pid) > mem_bytes:
                killed = "mem"
            if killed:
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    # -- it ended meanwhile (a zombie leader gives EPERM)
                    pass
                pid, status, ru = os.wait4(p.pid, 0)
                break
            elapsed = time.monotonic() - t0
            time.sleep(0.05 if elapsed < 1 or limit - elapsed < 1 else 0.5)
        wall = time.monotonic() - t0
        p.returncode = os.waitstatus_to_exitcode(status)
    # -- kill anything the run left in its group (a forked child)
    try:
        os.killpg(p.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass
    ACTIVE.discard(p.pid)
    # -- ru_maxrss is in bytes on macOS
    return killed, p.returncode, wall, ru.ru_maxrss


# -- the process groups of the runs going on, killed if this script is stopped
ACTIVE = set()


def stop(signum, frame):
    for g in list(ACTIVE):
        try:
            os.killpg(g, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    print(f"stopped by signal {signum}; {len(ACTIVE)} runs killed", flush=True)
    os._exit(128 + signum)


def settings(path, values):
    """writes values to path, or refuses if path holds other ones"""
    text = "".join(f"{k}: {v}\n" for k, v in values.items())
    if os.path.exists(path) and open(path).read() != text:
        sys.exit(f"ERROR: {path} holds other settings:\n{open(path).read()}"
                 f"not\n{text}")
    with open(path, "w") as f:
        f.write(text)


def group_rss(pgid):
    """Resident memory of process group pgid, in bytes"""
    out = subprocess.run(["ps", "-A", "-o", "pgid=,rss="], capture_output=True, text=True).stdout
    total = 0
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0] == str(pgid):
            total += int(parts[1]) * 1024
    return total


def machine_state(path, when):
    with open(path, "a") as f:
        f.write(f"== {when} {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
        for label, cmd in (("load", ["uptime"]),
                           ("cpu, cores, memory", ["sysctl", "-n", "machdep.cpu.brand_string",
                                                   "hw.ncpu", "hw.memsize"]),
                           ("macOS", ["sw_vers", "-productVersion"]),
                           ("seahorn", [os.path.join(BIN, "seahorn"), "--version"])):
            r = subprocess.run(cmd, capture_output=True, text=True)
            f.write(f"{label}: " + " ".join((r.stdout + r.stderr).split()) + "\n")
        ps = subprocess.run(["ps", "-A", "-o", "pid=,%cpu=,etime=,comm="], capture_output=True,
                            text=True).stdout
        busy = [l.strip() for l in ps.splitlines() if l.split() and float(l.split()[1]) > 50]
        f.write("processes over 50% CPU: " + ("; ".join(busy) if busy else "none") + "\n")


def selected(tasks, ids_file):
    if not ids_file:
        return tasks
    want = [l.split()[0] for l in open(ids_file) if l.strip() and not l.startswith("#")]
    by_id = {t["id"]: t for t in tasks}
    missing = [i for i in want if i not in by_id]
    if missing:
        sys.exit(f"ERROR: not in the manifest: {missing}")
    return [by_id[i] for i in want]


def prepare(args):
    manifest = os.path.abspath(args.manifest)
    bench = os.path.dirname(manifest)
    tasks = selected(read_manifest(manifest), args.ids)
    # -- B1: every file as the manifest has it, before anything runs
    bad = []
    for t in tasks:
        if t["task"] != "-" and sha(os.path.join(bench, t["task"])) != t["sha_task"]:
            bad.append(t["task"])
        if sha(os.path.join(bench, t["input"])) != t["sha_input"]:
            bad.append(t["input"])
    if bad:
        sys.exit(f"ERROR: {len(bad)} files differ from the manifest: {bad[:5]}")
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)
    settings(os.path.join(out, "prepare-settings.txt"),
             {"bound": BOUND, "front-end limit": FE_LIMIT, "targets": TARGETS,
              "clang": " ".join(CLANG_FLAGS), "manifest": sha(manifest)})
    fe_tsv = os.path.join(out, "fe.tsv")
    done = set()
    if os.path.exists(fe_tsv):
        done = {l.split("\t")[0] for l in open(fe_tsv)}
    else:
        with open(fe_tsv, "w") as f:
            f.write("\t".join(FE_COLUMNS) + "\n")
    lock = threading.Lock()

    def one(t):
        d = os.path.join(out, "tasks", t["id"])
        if os.path.isdir(d):
            shutil.rmtree(d)
        os.makedirs(d)
        src = os.path.join(bench, t["input"])
        inp = os.path.join(d, os.path.basename(src))
        text = open(src, encoding="latin-1").read()
        row = {"id": t["id"], "sha_input": sha(src), "wall": "0", "rc": "-", "reason": "",
               "target": TARGETS[t["model"]] if t["rewrite"] == "yes" else "sea"}
        if t["rewrite"] == "yes":
            new, why = rewrite_reach_error(text)
            if new is None:
                row.update(fe="not-run", reason=why)
                return row
            text = new
        with open(inp, "w", encoding="latin-1") as f:
            f.write(text)
        tmp = os.path.join(d, "tmp")
        os.makedirs(tmp)
        fe_in, wall0 = inp, 0.0
        if t["rewrite"] == "yes":
            fe_in = os.path.join(d, "input.bc")
            killed, rc, wall0, _ = run_limited(
                [CLANG] + CLANG_FLAGS + ["-target", row["target"], "-I" + INCLUDE, "-o", fe_in,
                                         inp], d, FE_LIMIT, 0, os.path.join(d, "clang.log"))
            if killed or rc != 0:
                row.update(fe="timeout" if killed else "error", wall=f"{wall0:.2f}",
                           rc=str(rc), reason="clang: " + (killed or f"exit {rc}"))
                return row
        cmd = ["sea", "bnd-fe", f"-m{t['model']}", "--inline", "--ignore-define-verifier-fns",
               f"--bound={BOUND}", f"--temp-dir={tmp}"]
        cmd += [] if t["flags"] == "-" else t["flags"].split()
        cmd += ["-o", os.path.join(d, "task.bc"), fe_in]
        killed, rc, wall, _ = run_limited(cmd, d, FE_LIMIT, 0, os.path.join(d, "fe.log"))
        shutil.rmtree(tmp, ignore_errors=True)
        wall += wall0
        row.update(wall=f"{wall:.2f}", rc=str(rc))
        if killed:
            row.update(fe="timeout", reason=f"killed after {FE_LIMIT} s")
        elif rc != 0 or not os.path.isfile(os.path.join(d, "task.bc")):
            row.update(fe="error", reason=f"exit {rc}")
        else:
            # -- the bitcode as text, for bench_check.py's evidence (B4)
            r = subprocess.run([LLVM_DIS, os.path.join(d, "task.bc"), "-o",
                                os.path.join(d, "task.ll")], capture_output=True, text=True)
            if r.returncode:
                row.update(fe="error", reason=f"llvm-dis: {r.stderr.strip()[:200]}")
            else:
                row["fe"] = "ok"
        return row

    todo = [t for t in tasks if t["id"] not in done]
    with cf.ThreadPoolExecutor(args.jobs) as ex:
        for row in ex.map(one, todo):
            with lock, open(fe_tsv, "a") as f:
                f.write("\t".join(row[c].replace("\t", " ") for c in FE_COLUMNS) + "\n")
            print(f"fe {row['id']} {row['fe']} {row['wall']}", flush=True)


def stat(text, name):
    m = re.findall(rf"^BRUNCH_STAT {re.escape(name)} (\S+)$", text, re.M)
    return m[-1] if m else "-"


def solve(args):
    manifest = os.path.abspath(args.manifest)
    tasks = selected(read_manifest(manifest), args.ids)
    index = {t["id"]: i for i, t in enumerate(read_manifest(manifest))}
    out = os.path.abspath(args.out)
    fe = {}
    for l in list(open(os.path.join(out, "fe.tsv")))[1:]:
        r = dict(zip(FE_COLUMNS, l.rstrip("\n").split("\t")))
        fe[r["id"]] = r
    missing = [t["id"] for t in tasks if t["id"] not in fe]
    if missing:
        sys.exit(f"ERROR: not prepared: {missing[:5]}")
    solvers = args.solvers.split(",")
    settings(os.path.join(out, f"{args.tag}-settings.txt"),
             {"limit": args.limit, "mem-gb": args.mem_gb, "solvers": args.solvers,
              "seahorn": " ".join(SEAHORN_ARGS), "seahorn-opt": " ".join(args.seahorn_opt),
              "manifest": sha(manifest)})
    tsv = os.path.join(out, f"{args.tag}.tsv")
    logs = os.path.join(out, "runs", args.tag)
    os.makedirs(logs, exist_ok=True)
    done = set()
    if os.path.exists(tsv):
        done = {tuple(l.split("\t")[:2]) for l in list(open(tsv))[1:]}
    else:
        with open(tsv, "w") as f:
            f.write("\t".join(RUN_COLUMNS) + "\n")
    lock = threading.Lock()

    def one(job):
        t, s, order = job
        row = {"id": t["id"], "solver": s, "order": str(order), "killed": "-", "rc": "-",
               "answers": "-", "discharged": "0", "wall": "-", "bmc": "-", "solve": "-",
               "dag": "-", "rss": "-", "log": "-", "load": "-"}
        if fe[t["id"]]["fe"] != "ok":
            return row
        base = os.path.join(logs, f"{t['id'].replace('/', '__')}.{s}")
        opts = [o.replace("@ENC", base + ".enc") for o in args.seahorn_opt]
        cmd = [os.path.join(BIN, "seahorn")] + SEAHORN_ARGS + [
            os.path.join(out, "tasks", t["id"], "task.bc"), f"--horn-bmc-solver={s}",
            "--horn-stats"] + opts
        row["load"] = f"{os.getloadavg()[0]:.2f}"
        wd = base + ".wd"
        os.makedirs(wd, exist_ok=True)
        killed, rc, wall, rss = run_limited(cmd, wd, args.limit, int(args.mem_gb * 2**30),
                                            base + ".log")
        shutil.rmtree(wd, ignore_errors=True)
        text = open(base + ".log", errors="replace").read()
        row.update(killed=killed or "-", rc=str(rc), wall=f"{wall:.2f}", rss=str(rss),
                   answers=",".join(re.findall(r"^(sat|unsat|unknown)$", text, re.M)) or "-",
                   discharged="1" if ("no assertion was found" in text
                                      or "The program has no main() function" in text) else "0",
                   bmc=stat(text, "BMC"), solve=stat(text, "BMC.solve"),
                   dag=stat(text, "bmc.dag_sz"), log=os.path.relpath(base + ".log", out))
        return row

    jobs = []
    for t in tasks:
        k = index[t["id"]] % len(solvers)
        for order, s in enumerate(solvers[k:] + solvers[:k]):
            if (t["id"], s) not in done:
                jobs.append((t, s, order))
    machine = os.path.join(out, f"{args.tag}-machine.txt")
    machine_state(machine, f"before ({len(jobs)} runs, {args.jobs} at a time)")
    with cf.ThreadPoolExecutor(args.jobs) as ex:
        for row in ex.map(one, jobs):
            with lock, open(tsv, "a") as f:
                f.write("\t".join(row[c] for c in RUN_COLUMNS) + "\n")
            print(f"{args.tag} {row['id']} {row['solver']} killed={row['killed']} "
                  f"answers={row['answers']} wall={row['wall']}", flush=True)
    machine_state(machine, "after")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["prepare", "solve"])
    ap.add_argument("manifest")
    ap.add_argument("out")
    ap.add_argument("--ids")
    ap.add_argument("--jobs", type=int)
    ap.add_argument("--tag", default="timed")
    ap.add_argument("--limit", type=float, default=120)
    ap.add_argument("--mem-gb", type=float, default=12)
    ap.add_argument("--solvers", default=",".join(SOLVERS))
    ap.add_argument("--seahorn-opt", action="append", default=[])
    args = ap.parse_args()
    for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        signal.signal(sig, stop)
    if args.what == "prepare":
        args.jobs = args.jobs or 4
        prepare(args)
    else:
        args.jobs = args.jobs or 1
        solve(args)


if __name__ == "__main__":
    main()
