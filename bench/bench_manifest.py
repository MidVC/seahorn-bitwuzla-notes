"""The benchmark set of plan 4.1, written once: every unreach-call task of
SV-COMP's BitVectors, Arrays and SoftwareSystems-AWS-C-Common sets, and the
random program p0046.

Usage: python3 -I scratch/bench_manifest.py BENCH [OUT]
  BENCH  $SEAHORN_BUILDS/bench: holds sv-benchmarks/ (a clone at tag
         svcomp26) and random/p0046.c
  OUT    the manifest (default BENCH/manifest-svcomp26.tsv); refused if it
         exists, since the set is fixed once

Each task file (.yml) is read strictly: only the keys and forms SV-COMP's
format 2.0 uses in these sets. A file that does not fit is listed as a
"#unreadable" line with the reason, never dropped. Columns (tab-separated):
  id       DIR/NAME of the task file, or random/p0046
  group    BitVectors, Arrays, AWS or random
  task     the task file, relative to BENCH ("-" for p0046)
  input    the input file, relative to BENCH
  verdict  true (no reachable error) or false
  model    32 (ILP32) or 64 (LP64)
  flags    extra front-end flags ("-" if none)
  rewrite  yes: reach_error's body is replaced (bench_run.py); no: as is
  sha_task, sha_input  SHA-256 of the two files
"""
import glob
import hashlib
import os
import re
import subprocess
import sys

SETS = [("BitVectors", "BitVectors.set"), ("Arrays", "Arrays.set"),
        ("AWS", "SoftwareSystems-AWS-C-Common.set")]
TAG = "svcomp26"
P0046 = "random/p0046.c"
COLUMNS = ["id", "group", "task", "input", "verdict", "model", "flags",
           "rewrite", "sha_task", "sha_input"]


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def read_task(path):
    """(input file name, unreach-call verdict or None, model); raises
    ValueError for anything outside the forms these sets use"""
    lines = [l.rstrip("\n") for l in open(path)]
    lines = [l for l in lines if l.strip() and not l.lstrip().startswith("#")]
    inp = version = model = language = None
    props = []  # [property file, verdict or None]
    section = None
    for l in lines:
        m = re.fullmatch(r"([a-z_]+):\s*(.*)", l)
        if m:
            key, val = m.group(1), m.group(2).strip()
            section = key
            if key == "format_version":
                version = val.strip("'\"")
            elif key == "input_files":
                if not val or val.startswith("["):
                    raise ValueError("input_files is not one file")
                inp = val.strip("'\"")
            elif key in ("properties", "options"):
                if val:
                    raise ValueError(f"{key} has an inline value")
            else:
                raise ValueError(f"unknown key {key}")
            continue
        if section == "properties":
            m = re.fullmatch(r"  - property_file:\s*(\S+)", l)
            if m:
                props.append([m.group(1), None])
                continue
            m = re.fullmatch(r"    expected_verdict:\s*(true|false)", l)
            if m and props and props[-1][1] is None:
                props[-1][1] = m.group(1)
                continue
            # -- memory safety's subproperty (valid-deref, ...), after its
            # -- verdict; not used here
            m = re.fullmatch(r"    subproperty:\s*[a-z-]+", l)
            if m and props and props[-1][1] is not None:
                continue
            raise ValueError(f"unexpected line in properties: {l!r}")
        if section == "options":
            m = re.fullmatch(r"  (language|data_model):\s*(\S+)", l)
            if m and m.group(1) == "language":
                language = m.group(2)
                continue
            if m and m.group(1) == "data_model":
                model = m.group(2)
                continue
            raise ValueError(f"unexpected line in options: {l!r}")
        raise ValueError(f"unexpected line: {l!r}")
    if version != "2.0":
        raise ValueError(f"format_version {version}")
    if language != "C":
        raise ValueError(f"language {language}")
    if model not in ("ILP32", "LP64"):
        raise ValueError(f"data_model {model}")
    if not inp or "/" in inp or not inp.endswith((".c", ".i")):
        raise ValueError(f"input file {inp}")
    reach = [p for p in props if os.path.basename(p[0]) == "unreach-call.prp"]
    if len(reach) > 1:
        raise ValueError("unreach-call.prp twice")
    if reach and reach[0][1] is None:
        raise ValueError("unreach-call.prp without a verdict")
    return inp, (reach[0][1] if reach else None), ("32" if model == "ILP32" else "64")


def main():
    bench = os.path.abspath(sys.argv[1])
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(bench, "manifest-svcomp26.tsv")
    if os.path.exists(out):
        sys.exit(f"ERROR: {out} exists; the set is written once")
    c = os.path.join(bench, "sv-benchmarks", "c")
    head = subprocess.run(["git", "-C", os.path.join(bench, "sv-benchmarks"), "rev-parse",
                           "HEAD", TAG + "^{commit}"], capture_output=True, text=True)
    commits = head.stdout.split()
    if head.returncode or len(commits) != 2 or commits[0] != commits[1]:
        sys.exit(f"ERROR: sv-benchmarks is not at {TAG}: {head.stdout} {head.stderr}")
    rows, unreadable, seen = [], [], set()
    for group, setfile in SETS:
        pats = [l.strip() for l in open(os.path.join(c, setfile))
                if l.strip() and not l.lstrip().startswith("#")]
        for pat in pats:
            ymls = sorted(glob.glob(os.path.join(c, pat)))
            if not ymls:
                sys.exit(f"ERROR: {setfile}: {pat} matches nothing (sparse checkout?)")
            for y in ymls:
                tid = os.path.relpath(y, c)[:-len(".yml")]
                if tid in seen:
                    sys.exit(f"ERROR: {tid} in two sets")
                seen.add(tid)
                try:
                    inp, verdict, model = read_task(y)
                except ValueError as e:
                    unreadable.append(f"#unreadable\t{tid}\t{e}")
                    continue
                if verdict is None:
                    continue  # not a reachability task
                src = os.path.join(os.path.dirname(y), inp)
                if not os.path.isfile(src):
                    unreadable.append(f"#unreadable\t{tid}\tno input {inp}")
                    continue
                rows.append([tid, group, os.path.relpath(y, bench),
                             os.path.relpath(src, bench), verdict, model, "-", "yes",
                             sha(y), sha(src)])
    p = os.path.join(bench, P0046)
    if not os.path.isfile(p):
        sys.exit(f"ERROR: no {p}")
    # -- p0046: error reachable (native runs, plan 1.10); -O0 as in its
    # -- random_programs.py configuration
    rows.append(["random/p0046", "random", "-", P0046, "false", "64", "-O0", "no",
                 "-", sha(p)])
    with open(out, "w") as f:
        f.write(f"# plan 4.1 benchmark set: sv-benchmarks {TAG} ({commits[0]}) and p0046\n")
        f.write("# written by scratch/bench_manifest.py; do not edit\n")
        for u in unreadable:
            f.write(u + "\n")
        f.write("\t".join(COLUMNS) + "\n")
        for r in rows:
            f.write("\t".join(r) + "\n")
    count = {}
    for r in rows:
        count[r[1]] = count.get(r[1], 0) + 1
    print(f"MANIFEST {out}: {len(rows)} tasks {count}; {len(unreadable)} unreadable; "
          f"sha256 {sha(out)}")


if __name__ == "__main__":
    main()
