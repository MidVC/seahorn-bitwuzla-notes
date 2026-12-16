"""Plan 4.1's tests of the benchmark tools (B2, B10): the rewrite on
hand-made inputs, the seahorn command against sea's own, and negative
controls of bench_check.py on doctored copies of a run.

Usage: python3 -I scratch/bench_controls.py MANIFEST RUN --ids FILE --limit S
  RUN  a run of run_bench.sh on those tasks with the parts timed, formulas
       and models (it must pass bench_check.py); it is copied, never changed

Each control doctors a copy and must make bench_check.py fail with its own
message; each classification test checks the class bench_check.py gives.
Prints "CONTROL name: ..." lines, then "BENCH CONTROLS n/n".
"""
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bench_check  # noqa: E402
import bench_run  # noqa: E402

results = []


def record(name, ok, detail=""):
    results.append(ok)
    print(f"CONTROL {name}: {'as expected' if ok else 'NOT AS EXPECTED'}"
          + (f" ({detail})" if detail else ""), flush=True)


def test_rewrite():
    """B2: the four forms, a '}' in a string, and refusals; and the
    checker's own test of a rewrite"""
    before = "extern int __VERIFIER_nondet_int(void);\nvoid reach_error();\n"
    after = ("\nint main() { if (__VERIFIER_nondet_int()) { reach_error(); }\n"
             "  return 0; }\n")
    forms = {
        "one line": 'void reach_error() { __assert_fail("0", "f.c", 3, "reach_error"); }',
        "assert(0)": "void reach_error() { assert(0); }",
        "glibc __extension__": 'void reach_error() { ((void) sizeof ((0) ? 1 : 0), '
                               '__extension__ ({ if (0) ; else __assert_fail ("0", "f.c", '
                               '3, __extension__ __PRETTY_FUNCTION__); })); }',
        "several lines": 'void reach_error() {\n  __assert_fail("0", "f.i", 208,\n'
                         '                "reach_error");\n}',
        "void parameter": "void reach_error(void) { __assert_fail(\"0\", \"f.c\", 3, \"x\"); }",
        "brace in a string": 'void reach_error() { __assert_fail("}", "f.c", 3, "{"); }',
        "brace in a comment": 'void reach_error() { /* } */ __assert_fail("0", "f.c", 3, "x"); }',
    }
    for name, d in forms.items():
        orig = before + d + after
        new, why = bench_run.rewrite_reach_error(orig)
        want = bench_run.DECL + before + bench_run.REPL + after
        record(f"rewrite: {name}", new == want and why == "" and
               bench_check.rewrite_ok(orig, new) == "", why)
    for name, text in {
            "no definition": before + after,
            "two definitions": before + forms["one line"] + "\n" + forms["assert(0)"] + after,
            "no end": before + "void reach_error() { __assert_fail(\"0\"" + after}.items():
        new, why = bench_run.rewrite_reach_error(text)
        record(f"rewrite refuses: {name}", new is None and why != "", why)
    # -- the checker's test rejects rewrites that do more or less
    orig = before + forms["one line"] + after
    good = bench_run.DECL + before + bench_run.REPL + after
    for name, bad in {
            "a change elsewhere": good.replace("return 0", "return 1"),
            "no declaration": good[len(bench_run.DECL):],
            "the definition kept": bench_run.DECL + orig,
            "the next function taken too": bench_run.DECL + before + bench_run.REPL + "\n",
            "the replacement twice": good + bench_run.REPL}.items():
        why = bench_check.rewrite_ok(orig, bad)
        record(f"rewrite check rejects: {name}", why != "", why)


def test_command(tmp):
    """the seahorn command bench_run.py uses is the one sea bpf builds"""
    src = os.path.join(tmp, "cmd.c")
    with open(src, "w") as f:
        f.write("extern void __VERIFIER_error(void) __attribute__((noreturn));\n"
                "extern int __VERIFIER_nondet_int(void);\n"
                "int main() { if (__VERIFIER_nondet_int() == 3) __VERIFIER_error(); return 0; }\n")
    flags = ["-m64", "--inline", "--ignore-define-verifier-fns", f"--bound={bench_run.BOUND}"]
    env = dict(os.environ, PATH=bench_run.BIN + ":" + os.environ["PATH"])
    bpf = subprocess.run(["sea", "bpf"] + flags + ["--bmc=opsem", "--horn-bmc-solver=smt-bw", src],
                         cwd=tmp, capture_output=True, text=True, env=env)
    fe = subprocess.run(["sea", "bnd-fe"] + flags + ["-o", os.path.join(tmp, "t.bc"), src],
                        cwd=tmp, capture_output=True, text=True, env=env)
    lines = [l.split() for l in (bpf.stdout + bpf.stderr).splitlines()
             if l.startswith("/") and "/bin/" in l]
    fe_lines = [l.split() for l in (fe.stdout + fe.stderr).splitlines()
                if l.startswith("/") and "/bin/" in l]
    sh = [l for l in lines if os.path.basename(l[0]) == "seahorn"]
    ok = len(sh) == 1
    if ok:
        args = sh[0][1:]
        bc = [i for i, a in enumerate(args) if a.endswith(".bc")]
        ok = len(bc) == 1 and args[:bc[0]] == bench_run.SEAHORN_ARGS and \
            args[bc[0] + 1:] == ["--horn-bmc-solver=smt-bw"]
    record("seahorn command is sea bpf's", ok and "sat" in bpf.stdout.split(),
           " ".join(sh[0][1:]) if sh else "no seahorn line")
    # -- bench_run.py's own clang step: sea's flags but the target
    cl = [l for l in lines if os.path.basename(l[0]).startswith("clang")]
    flags = []
    if len(cl) == 1:
        it = iter(cl[0][1:])
        for a in it:
            if a in ("-arch", "-o"):
                next(it, None)
            elif not (re.fullmatch(r"-m(32|64)", a) or a.startswith(("--sysroot=", "-I"))
                      or a == src):
                flags.append(a)
    record("the clang flags are sea's", flags == bench_run.CLANG_FLAGS, " ".join(flags))

    def shape(cmds):  # tools and flags, without file names
        return [[os.path.basename(c[0])] + [a for a in c[1:] if not a.startswith("/")]
                for c in cmds]
    record("bnd-fe is bpf without seahorn",
           shape(fe_lines) == shape([l for l in lines if l not in sh]),
           f"{len(fe_lines)} and {len(lines) - len(sh)} commands")


def test_runner(tmp):
    """bench_run.run_limited on small Python programs (planted bugs, step 4.1):
    the time limit, the memory guard, and an exit by a signal"""
    def run(code, limit, mem_bytes):
        return bench_run.run_limited([sys.executable, "-I", "-c", code], tmp, limit, mem_bytes,
                                     os.path.join(tmp, "runner.log"))
    killed, rc, wall, _ = run("import time; time.sleep(1.6); print('sat')", 1.0, 0)
    record("runner: a run past the limit is killed for time",
           killed == "time" and 1.0 <= wall < 1.5, f"killed={killed!r} wall={wall:.2f}")
    # -- random bytes, so macOS cannot compress them out of the resident count
    killed, rc, wall, _ = run("import os, time; b = os.urandom(128 * 2**20); time.sleep(8)",
                              30, 64 * 2**20)
    record("runner: a run past the memory guard is killed for memory",
           killed == "mem" and wall < 8, f"killed={killed!r} wall={wall:.2f}")
    killed, rc, wall, _ = run("import os, signal; print('sat', flush=True); "
                              "os.kill(os.getpid(), signal.SIGKILL)", 30, 0)
    record("runner: a run ended by a signal has a non-zero exit code",
           killed == "" and rc == -signal.SIGKILL, f"killed={killed!r} rc={rc}")


def test_manifest(tmp):
    """bench_manifest.py on a small made-up sv-benchmarks tree: an unreadable
    task file is listed, never dropped; the verdict is unreach-call's even
    when another property comes first; the data model"""
    bench = os.path.join(tmp, "manifest-bench")
    c = os.path.join(bench, "sv-benchmarks", "c")
    yml = ("format_version: '2.0'\ninput_files: '{inp}'\nproperties:\n{props}"
           "options:\n  language: C\n  data_model: {model}\n")
    reach = "  - property_file: ../properties/unreach-call.prp\n    expected_verdict: {v}\n"
    files = {
        "BitVectors.set": "bv/*.yml\n", "Arrays.set": "ar/*.yml\n",
        "SoftwareSystems-AWS-C-Common.set": "aws/*.yml\n",
        "bv/good.yml": yml.format(inp="good.c", props=reach.format(v="false"), model="ILP32"),
        "bv/good.c": "int main() { return 0; }\n",
        "ar/bad.yml": yml.format(inp="bad.c", props=reach.format(v="true"), model="ILP32")
        + "unknown_key: 1\n",
        "ar/bad.c": "int main() { return 0; }\n",
        "ar/noinput.yml": yml.format(inp="missing.c", props=reach.format(v="true"),
                                     model="ILP32"),
        "aws/second.yml": yml.format(
            inp="second.c", model="LP64",
            props="  - property_file: ../properties/no-overflow.prp\n"
                  "    expected_verdict: true\n" + reach.format(v="false")),
        "aws/second.c": "int main() { return 0; }\n"}
    for name, text in files.items():
        p = os.path.join(c, name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w").write(text)
    os.makedirs(os.path.join(bench, "random"))
    open(os.path.join(bench, "random", "p0046.c"), "w").write("int main() { return 0; }\n")
    git = ["git", "-C", os.path.join(bench, "sv-benchmarks"), "-c", "user.name=control",
           "-c", "user.email=control@example.invalid", "-c", "commit.gpgsign=false",
           "-c", "core.hooksPath=/dev/null"]
    for args in (["init", "-q"], ["commit", "-q", "--allow-empty", "-m", "control"],
                 ["tag", "svcomp26"]):
        subprocess.run(git + args, capture_output=True, check=True)
    out = os.path.join(tmp, "manifest-control.tsv")
    r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "bench_manifest.py"), bench, out],
                       capture_output=True, text=True)
    lines = open(out).read().splitlines() if os.path.exists(out) else []
    unreadable = sorted(l.split("\t")[1] for l in lines if l.startswith("#unreadable\t"))
    rows = {l.split("\t")[0]: l.split("\t") for l in lines
            if l and not l.startswith(("#", "id\t"))}
    record("manifest: unreadable task files are listed", r.returncode == 0 and
           unreadable == ["ar/bad", "ar/noinput"], f"rc {r.returncode}, {unreadable}")
    record("manifest: the verdict is unreach-call's, the data model the task's",
           sorted(rows) == ["aws/second", "bv/good", "random/p0046"]
           and rows["aws/second"][4:6] == ["false", "64"] and rows["bv/good"][4:6] == ["false", "32"],
           str({k: v[4:6] for k, v in rows.items()}))


def doctored_manifest(manifest, change):
    """a copy of manifest next to it (prepare reads the files relative to its
    directory) with change(row dict) applied to the first row it accepts"""
    p = os.path.join(os.path.dirname(os.path.abspath(manifest)),
                     f"manifest-control-{os.getpid()}-prepare.tsv")
    lines = open(manifest).read().split("\n")
    head = None
    for k, l in enumerate(lines):
        if l.startswith("id\t"):
            head = l.split("\t")
        elif head and l and not l.startswith("#"):
            d = dict(zip(head, l.split("\t")))
            if change(d):
                lines[k] = "\t".join(d[c] for c in head)
                break
    open(p, "w").write("\n".join(lines))
    return p


def test_prepare_and_resume(manifest, tmp, ids):
    """bench_run.py prepare refuses a task file or input that is not the
    manifest's, before anything runs; solve, run twice, does no run twice"""
    task = sorted(i for i in ids if i.startswith("bitvector/"))[0]
    idf = os.path.join(tmp, "one-task.txt")
    open(idf, "w").write(task + "\n")
    for name, col in (("task file", "sha_task"), ("input", "sha_input")):
        mf = doctored_manifest(manifest, lambda d: d["id"] == task and not d.update({col: "0" * 64}))
        out = os.path.join(tmp, f"prepare-{col}")
        r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "bench_run.py"), "prepare",
                            mf, out, "--ids", idf], capture_output=True, text=True)
        os.remove(mf)
        record(f"prepare refuses a {name} that is not the manifest's",
               r.returncode != 0 and "differ from the manifest" in r.stdout + r.stderr
               and not os.path.exists(os.path.join(out, "fe.tsv")),
               f"rc {r.returncode}")
    # -- resume: two tasks whose front end failed, so no seahorn runs
    out = os.path.join(tmp, "resume")
    os.makedirs(out)
    two = sorted(ids)[:2]
    idf2 = os.path.join(tmp, "two-tasks.txt")
    open(idf2, "w").write("".join(i + "\n" for i in two))
    with open(os.path.join(out, "fe.tsv"), "w") as f:
        f.write("\t".join(bench_run.FE_COLUMNS) + "\n")
        for i in two:
            f.write("\t".join([i, "error", "0", "1", "-", "-", "control"]) + "\n")
    cmd = [sys.executable, "-I", os.path.join(HERE, "bench_run.py"), "solve", manifest, out,
           "--ids", idf2, "--solvers", "smt-bw,smt-z3", "--limit", "5"]
    rcs = [subprocess.run(cmd, capture_output=True, text=True).returncode for _ in range(2)]
    keys = [tuple(l.split("\t")[:2]) for l in list(open(os.path.join(out, "timed.tsv")))[1:]]
    record("solve, run twice, does each run once",
           rcs == [0, 0] and len(keys) == 4 and len(set(keys)) == 4,
           f"exit codes {rcs}, {len(keys)} rows")


def check(manifest, run, args, extra=()):
    r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "bench_check.py"), manifest,
                        run] + args + list(extra), capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def rows(path):
    with open(path) as f:
        lines = [l.rstrip("\n").split("\t") for l in f]
    return lines[0], lines[1:]


def write_rows(path, head, body):
    with open(path, "w") as f:
        for r in [head] + body:
            f.write("\t".join(r) + "\n")


def edit_row(run, tag, pred, change, log_edit=None):
    """change(row dict) on the first row of TAG.tsv with pred(row dict); and
    log_edit(text) on its log. Returns the row's (id, solver)"""
    head, body = rows(os.path.join(run, f"{tag}.tsv"))
    for r in body:
        d = dict(zip(head, r))
        if pred(d):
            change(d)
            r[:] = [d[c] for c in head]
            if log_edit:
                p = os.path.join(run, d["log"])
                text = open(p, errors="replace").read()
                open(p, "w").write(log_edit(text))
            write_rows(os.path.join(run, f"{tag}.tsv"), head, body)
            return d["id"], d["solver"]
    raise SystemExit(f"ERROR: no row to doctor in {tag}")


def main():
    manifest, run0 = sys.argv[1], os.path.abspath(sys.argv[2])
    rest = sys.argv[3:]
    test_rewrite()
    tmp = tempfile.mkdtemp(prefix="bench-controls-")
    test_command(tmp)
    test_runner(tmp)
    test_manifest(tmp)
    base = rest + ["--formulas", "formulas", "--models", "models"]
    rc, out = check(manifest, run0, base)
    record("the run itself passes", rc == 0, out.strip().splitlines()[-1])
    bench = os.path.dirname(os.path.abspath(manifest))

    def ids_in_run(run):
        return {l.split("\t")[0] for l in list(open(os.path.join(run, "fe.tsv")))[1:]}

    def setting(tag, key, default):
        p = os.path.join(run0, f"{tag}-settings.txt")
        for l in open(p) if os.path.exists(p) else []:
            if l.startswith(key + ": "):
                return float(l.split(": ", 1)[1])
        return default
    limit = float(rest[rest.index("--limit") + 1]) if "--limit" in rest else 120.0

    test_prepare_and_resume(manifest, tmp, ids_in_run(run0))

    def sat_row(d):
        return d["solver"] == "smt-z3" and d["answers"] == "sat"

    def control(name, expect, doctor, extra=()):
        run = os.path.join(tmp, re.sub(r"\W+", "_", name))
        shutil.copytree(run0, run, symlinks=True)
        extra = list(extra)
        doctor(run, extra)
        mf = manifest
        if extra[:1] == ["--manifest"]:
            mf, extra = extra[1], extra[2:]
        rc, out = check(mf, run, base + extra)
        record(name, rc != 0 and expect in out,
               "failed" if rc else "PASSED")
        shutil.rmtree(run, ignore_errors=True)

    def classified(name, want, doctor):
        run = os.path.join(tmp, re.sub(r"\W+", "_", name))
        shutil.copytree(run0, run, symlinks=True)
        key = doctor(run)
        cls = os.path.join(run, "classes.out")
        check(manifest, run, rest + ["--classes", cls])
        got = [l.split("\t")[2].strip() for l in open(cls) if tuple(l.split("\t")[:2]) == key]
        record(name, got == [want], f"{key}: {got}")
        shutil.rmtree(run, ignore_errors=True)

    def swap_answer(text, a, b):
        return re.sub(rf"^{a}$", b, text, flags=re.M)

    # -- B4
    control("a disagreement", "the solvers disagree",
            lambda run, x: edit_row(run, "timed", sat_row,
                                    lambda d: d.update(answers="unsat"),
                                    lambda t: swap_answer(t, "sat", "unsat")))
    # -- B3
    def missing(run, x):
        head, body = rows(os.path.join(run, "timed.tsv"))
        write_rows(os.path.join(run, "timed.tsv"), head, body[1:])
    control("a missing row", "no row for", missing)
    control("a class count off by one", "the classes sum to", missing)

    def duplicate(run, x):
        head, body = rows(os.path.join(run, "timed.tsv"))
        write_rows(os.path.join(run, "timed.tsv"), head, body + [body[0]])
    control("a duplicate row", "two rows for", duplicate)

    def extra_row(run, x):
        head, body = rows(os.path.join(run, "timed.tsv"))
        r = list(body[0])
        r[head.index("solver")] = "yices"
        write_rows(os.path.join(run, "timed.tsv"), head, body + [r])
    control("a row for another solver", "not in the set", extra_row)
    control("BMC.solve over the wall time", "does not hold",
            lambda run, x: edit_row(run, "timed", sat_row,
                                    lambda d: d.update(solve="99.00", bmc="99.00"),
                                    lambda t: re.sub(r"^BRUNCH_STAT BMC(\.solve)? \S+$",
                                                     lambda m: m.group(0).rsplit(" ", 1)[0]
                                                     + " 99.00", t, flags=re.M)))
    control("memory in kB", "not plausible",
            lambda run, x: edit_row(run, "timed", sat_row,
                                    lambda d: d.update(rss=str(int(d["rss"]) // 1024))))
    control("a run over the limit", "over the limit",
            lambda run, x: edit_row(run, "timed", sat_row,
                                    lambda d: d.update(wall="999.00")))
    control("killed before the limit", "under the limit",
            lambda run, x: edit_row(run, "timed", lambda d: d["killed"] == "time",
                                    lambda d: d.update(wall="1.00")))
    control("a row that is not its log", "is not its log's",
            lambda run, x: edit_row(run, "timed", sat_row, lambda d: d.update(answers="unsat")))

    def fe_failed(run, x):
        head, body = rows(os.path.join(run, "fe.tsv"))
        _, runs_ = rows(os.path.join(run, "timed.tsv"))
        solved = {r[0] for r in runs_ if r[5] == "sat"}
        for r in body:
            if r[0] in solved:
                r[1] = "error"
                break
        write_rows(os.path.join(run, "fe.tsv"), head, body)
    control("a front-end failure with runs", "the front end gave no bitcode", fe_failed)

    def wrong_target(run, x):
        for i in sorted(ids_in_run(run)):
            ll = os.path.join(run, "tasks", i, "task.ll")
            if i.startswith("bitvector/") and os.path.exists(ll):
                text = open(ll).read()
                open(ll, "w").write(re.sub(r'^target triple = "[^"]*"',
                                           'target triple = "armv4t-apple-macosx16.0.0"',
                                           text, count=1, flags=re.M))
                return
    control("compiled for this Mac, not SV-COMP's platform", "task.ll is for", wrong_target)

    def bw_alone(run, x):
        # -- gcd_1 (verdict true, sat with U evidence): the Z3 engines time out
        for s in ("smt-z3", "z3"):
            edit_row(run, "timed", lambda d, s=s: d["id"] == "bitvector/gcd_1" and d["solver"] == s,
                     lambda d: d.update(killed="time", wall="31.00"))
    control("a sat from smt-bw alone on a true task, with U", "sat from smt-bw alone", bw_alone)
    control("answers disagree across runs", "disagree across runs",
            lambda run, x: edit_row(run, "formulas", lambda d: d["answers"] == "sat",
                                    lambda d: d.update(answers="unsat"),
                                    lambda t: swap_answer(t, "sat", "unsat")))

    def confirm_contradicts(run, x):
        # -- a task smt-bw decided becomes smt-bw's alone (the Z3 engines time
        # -- out), and its confirm run answers the other way
        head, body = rows(os.path.join(run, "timed.tsv"))
        d = next(dict(zip(head, r)) for r in body if r[1] == "smt-bw" and r[3] == "-"
                 and r[4] == "0" and r[5] in ("sat", "unsat"))
        i, other = d["id"], "unsat" if d["answers"] == "sat" else "sat"
        for s in ("smt-z3", "z3"):
            edit_row(run, "timed", lambda d, s=s: d["id"] == i and d["solver"] == s,
                     lambda d: d.update(killed="time", wall=f"{limit + 1:.2f}"))
        p = os.path.join(run, "confirm.tsv")
        chead, cbody = rows(p) if os.path.exists(p) else (bench_check.RUN_COLUMNS, [])
        log = os.path.join("runs", "confirm", i.replace("/", "__") + ".smt-z3.log")
        os.makedirs(os.path.join(run, "runs", "confirm"), exist_ok=True)
        open(os.path.join(run, log), "w").write(
            f"{other}\nBRUNCH_STAT BMC 1.00\nBRUNCH_STAT BMC.solve 0.50\nBRUNCH_STAT bmc.dag_sz 10\n")
        row = dict(id=i, solver="smt-z3", order="0", killed="-", rc="0", answers=other,
                   discharged="0", wall="2.00", bmc="1.00", solve="0.50", dag="10",
                   rss=str(64 * 2**20), log=log, load="1.00")
        write_rows(p, chead, [r for r in cbody if r[0] != i] + [[row[c] for c in chead]])
        x[:] = ["--confirm", "confirm", "--confirm-limit", str(setting("confirm", "limit", 600))]
    control("a confirm answer against smt-bw's", "disagree across runs", confirm_contradicts)
    control("check-model not shown reaching Bitwuzla", "does not show check-model",
            lambda run, x: edit_row(run, "models", lambda d: d["answers"] == "sat",
                                    lambda d: None,
                                    lambda t: re.sub(r"^Bitwuzla options: .*$", "", t,
                                                     flags=re.M)))

    # -- B1
    def fe_sha(run, x):
        head, body = rows(os.path.join(run, "fe.tsv"))
        body[0][head.index("sha_input")] = "0" * 64
        write_rows(os.path.join(run, "fe.tsv"), head, body)
    control("prepared from another input", "not the manifest's", fe_sha)

    doctored_manifests = []

    def other_manifest(change):
        def doctor(run, x):
            p = os.path.join(bench, f"manifest-control-{os.getpid()}-{len(doctored_manifests)}.tsv")
            lines = open(manifest).read().split("\n")
            head = None
            for k, l in enumerate(lines):
                if l.startswith("id\t"):
                    head = l.split("\t")
                elif head and l and not l.startswith("#"):
                    d = dict(zip(head, l.split("\t")))
                    if change(d, run):
                        lines[k] = "\t".join(d[c] for c in head)
                        break
            open(p, "w").write("\n".join(lines))
            doctored_manifests.append(p)
            x[:] = ["--manifest", p]
        return doctor

    control("an input that is not the manifest's", "differs from the manifest",
            other_manifest(lambda d, run: d["id"] in ids_in_run(run)
                           and not d.update(sha_input="1" * 64)))

    def true_verdict(d, run):
        _, runs_ = rows(os.path.join(run, "timed.tsv"))
        sat = {r[0] for r in runs_ if r[5] == "sat"}
        if d["id"] in sat and d["verdict"] == "false":
            d["verdict"] = "true"
            # -- no evidence of U or M for it
            ll = os.path.join(run, "tasks", d["id"], "task.ll")
            text = open(ll).read()
            open(ll, "w").write(bench_check.MEMOP.sub("call void @llvm.no.op(", text))
            for r in runs_:
                if r[0] == d["id"] and r[12] != "-":
                    p = os.path.join(run, r[12])
                    open(p, "w").write(open(p).read().replace("Warning: unhandled instruction",
                                                              "Warning: handled instruction"))
            return True
        return False
    control("an unexplained sat on a true task", "with no explanation", other_manifest(true_verdict))

    # -- B2
    def changed_input(run, x):
        for i in sorted(ids_in_run(run)):
            d = os.path.join(run, "tasks", i)
            src = [f for f in os.listdir(d) if f.endswith((".c", ".i"))]
            if src and i.startswith("bitvector/"):
                p = os.path.join(d, src[0])
                open(p, "a").write("\nint extra;\n")
                return
    control("an input changed outside reach_error", "differs outside reach_error", changed_input)

    # -- B6, B7
    def different_formula(run, x):
        encs = []
        for root, _, files in os.walk(os.path.join(run, "runs", "formulas")):
            encs += [os.path.join(root, f) for f in files if f.endswith(".enc")]
        open(sorted(encs)[0], "a").write("DIFFERENT\t1ms\tdoctored\n")
    control("a formula DIFFERENT from Z3's", "DIFFERENT from Z3's", different_formula)

    def different_unanswered(run, x):
        # -- a run that answered, made a time-out, with DIFFERENT in its file
        head, body = rows(os.path.join(run, "formulas.tsv"))
        for r in body:
            d = dict(zip(head, r))
            enc = os.path.join(run, d["log"][:-len(".log")] + ".enc") if d["log"] != "-" else ""
            if enc and os.path.exists(enc) and d["killed"] == "-" and d["answers"] in ("sat", "unsat"):
                d.update(killed="time", wall=f"{setting('formulas', 'limit', 300) + 1:.2f}")
                r[:] = [d[c] for c in head]
                write_rows(os.path.join(run, "formulas.tsv"), head, body)
                open(enc, "a").write("DIFFERENT\t1ms\tdoctored\n")
                return
        raise SystemExit("ERROR: no formula run to doctor")
    control("a formula DIFFERENT in a run that did not answer", "DIFFERENT from Z3's",
            different_unanswered)
    control("a failed model check", "model check failed",
            lambda run, x: edit_row(run, "models", lambda d: d["answers"] == "sat",
                                    lambda d: None,
                                    lambda t: t + "\n[bitwuzla] model check failed\n"))

    def model_missing(run, x):
        head, body = rows(os.path.join(run, "models.tsv"))
        write_rows(os.path.join(run, "models.tsv"), head, body[1:])
    control("a sat task without its model check", "no row for", model_missing)

    # -- the reference (verify_all's row)
    def ref_differs(run, x):
        ref = run + "-ref"
        shutil.copytree(run0, ref, symlinks=True)
        edit_row(ref, "timed", sat_row, lambda d: d.update(answers="unsat"),
                 lambda t: swap_answer(t, "sat", "unsat"))
        x[:] = ["--reference", ref]
    control("an answer not the reference's", "reference:", ref_differs)

    # -- B8: times far apart in a repeat
    def far_repeat(run, x):
        head, body = rows(os.path.join(run, "timed.tsv"))
        picks = bench_check.pick_repeat(
            [t for t in bench_check.manifest(manifest) if t["id"] in ids_in_run(run)],
            {(r[0], r[1]): dict(zip(head, r), **{"class": "sat" if r[5] == "sat" else
                                                 "unsat" if r[5] == "unsat" else "x"})
             for r in body}, ["smt-bw", "smt-z3", "z3"], 50)
        rep = []
        os.makedirs(os.path.join(run, "runs", "repeat"), exist_ok=True)
        for r in body:
            if r[0] in picks:
                d = dict(zip(head, r))
                if d["log"] != "-":
                    new = os.path.join("runs", "repeat", os.path.basename(d["log"]))
                    text = open(os.path.join(run, d["log"])).read()
                    if d["solve"] not in ("-",) and float(d["solve"]) >= 1:
                        f = lambda m: f"{m.group(1)} {float(m.group(2)) * 0.4:.2f}"
                        text = re.sub(r"^(BRUNCH_STAT BMC(?:\.solve)?) (\S+)$", f, text,
                                      flags=re.M)
                        d["solve"] = f"{float(d['solve']) * 0.4:.2f}"
                        d["bmc"] = f"{float(d['bmc']) * 0.4:.2f}"
                    open(os.path.join(run, new), "w").write(text)
                    d["log"] = new
                rep.append([d[c] for c in head])
        write_rows(os.path.join(run, "repeat.tsv"), head, rep)
        x[:] = ["--repeat", "repeat"]
    control("repeated times 60% apart", "median relative difference", far_repeat)

    # -- B5: how runs are classified
    def fe_error(run):
        head, body = rows(os.path.join(run, "fe.tsv"))
        _, runs_ = rows(os.path.join(run, "timed.tsv"))
        i = runs_[0][0]
        for r in body:
            if r[0] == i:
                r[1] = "error"
        write_rows(os.path.join(run, "fe.tsv"), head, body)
        return (i, runs_[0][1])
    classified("a front-end error is fe-error", "fe-error", fe_error)
    classified("a time-out with an answer is a time-out", "timeout",
               lambda run: edit_row(run, "timed", sat_row,
                                    lambda d: d.update(killed="time", wall="31.00")))
    classified("a memout with an answer is a memout", "memout",
               lambda run: edit_row(run, "timed", sat_row, lambda d: d.update(killed="mem")))
    classified("an answer after a non-zero exit is an error", "error",
               lambda run: edit_row(run, "timed", sat_row, lambda d: d.update(rc="1")))
    classified("two answers are an error", "error",
               lambda run: edit_row(run, "timed", sat_row, lambda d: d.update(answers="sat,sat"),
                                    lambda t: t + "\nsat\n"))
    classified("no answer and no discharge is an error", "error",
               lambda run: edit_row(run, "timed", sat_row,
                                    lambda d: d.update(answers="-", solve="-", bmc="-", dag="-"),
                                    lambda t: re.sub(r"^(sat|BRUNCH_STAT (BMC|BMC\.solve|bmc\.dag_sz) .*)$",
                                                     "", t, flags=re.M)))

    for p in doctored_manifests:
        os.remove(p)
    shutil.rmtree(tmp, ignore_errors=True)
    n, ok = len(results), sum(results)
    print(f"BENCH CONTROLS {ok}/{n}")
    sys.exit(0 if ok == n else 1)


if __name__ == "__main__":
    main()
