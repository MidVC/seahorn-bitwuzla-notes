#!/usr/bin/env python3
# Plan 1.8, criteria E1-E3: the SMT-LIB file that -o writes with smt-bw.
#
# E1 (examples): every scratch/mwe example with an "Expected:" answer is run
#    with --horn-bmc-solver=smt-bw and -o; the standalone z3 and bitwuzla
#    must read the file and give the expected answer.
# E2 (opsem, opsem2): every RUN line is rerun with smt-bw and -o (through
#    rerun_lit_tests.py, so the RUN lines lit skipped after a failing one are
#    included); both binaries must read each file (no lambda in it), and
#    their answers must equal the in-process answer where they answer.
# E3: the same RUN lines with smt-z3 and -o; Z3 must prove the smt-bw
#    file's formula equal to the smt-z3 file's (constants match by name).
#    UNDECIDED is allowed only for a formula with a quantifier.
#
# Usage: python3 -I scratch/check_smtlib_output.py LITDIR TESTDIR OUTDIR
#   LITDIR holds opsem-smt-{z3,bw}.log, opsem2-smt-{z3,bw}.log and
#   opsem2-patched/ (as verify_all.sh's lit run leaves them); TESTDIR is the
#   installed test directory (its opsem/). Prints one line per file, then
#   SMTLIB lines with the counts; exits 1 if a criterion fails.
#
# Since plans 1.9/1.10 (journal of 2026-11-19), for other suites:
#   SUITES="name:Z3DIR:BWDIR ..." replaces opsem/opsem2: LITDIR then holds
#     name-smt-z3.log and name-smt-bw.log, and each solver's RUN lines are
#     read from its own copy of the suite (run_more_suites.sh makes them);
#   SKIP_EXAMPLES=1 leaves out E1;
#   SELF_CHECK=1 runs bitwuzla with --check-model --check-unsat-core
#     --produce-unsat-cores, its own check of each model and core (criterion
#     B1): a failed self-check prints an error, which counts as a read
#     error. A suite with no RUN lines fails.
#   SKIP_EQUIV=1 leaves out E3 (equality with smt-z3's file): SeaHorn's
#     front end is not deterministic on some tests of the other suites (two
#     smt-z3 runs write formulas with different names), so a comparison of
#     two runs' files proves nothing there.
# A missing or empty file is right only when no solver ran (in-process
# answer none: a front-end failure, or every assertion discharged).
import os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

litdir, testdir, out = sys.argv[1], sys.argv[2], sys.argv[3]
URA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(URA, 'scratch')
BUILDS = os.environ.get('SEAHORN_BUILDS', os.path.expanduser('~/builds/seahorn'))
RUN_BIN = os.path.join(BUILDS, 'build', 'run', 'bin')
Z3 = os.environ.get('Z3_BIN', '/opt/homebrew/bin/z3')
BITWUZLA = os.environ.get('BITWUZLA_BIN',
                          os.path.expanduser('~/opt/bitwuzla-0.9.1/bin/bitwuzla'))
Z3_PY = os.environ.get('Z3_PYTHONPATH', '/opt/homebrew/opt/z3/lib/python3.14/site-packages')
LIMIT_S = 60
NO_FORMULA = '; Bitwuzla adapter: no formula written'
os.makedirs(out, exist_ok=True)
env = dict(os.environ, PATH=RUN_BIN + ':' + os.environ.get('PATH', ''))


def run(argv, timeout, **kw):
    """(output, timed out)"""
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, **kw)
        return p.stdout + p.stderr, False
    except subprocess.TimeoutExpired as e:
        return (e.stdout or b'').decode() if isinstance(e.stdout, bytes) else (e.stdout or ''), True


def binary_answer(argv):
    """sat, unsat, unknown, timeout, or 'error: ...'"""
    text, timed_out = run(argv, LIMIT_S * 2)
    if timed_out:
        return 'timeout'
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    # -- z3 -T prints "timeout" when its time limit runs out
    if 'timeout' in lines:
        return 'timeout'
    errors = [l for l in lines if 'error' in l.lower()]
    if errors:
        return 'error: ' + errors[0][:200]
    answers = [l for l in lines if l in ('sat', 'unsat', 'unknown')]
    return answers[-1] if answers else 'error: no answer: ' + ' '.join(lines)[:200]


# -- --check-unsat-core checks nothing unless cores are produced
# -- (check_unsat_core.cpp:25-28; found by the review of 2026-11-19)
SELF_CHECK = (['--check-model', '--check-unsat-core', '--produce-unsat-cores']
              if os.environ.get('SELF_CHECK') == '1' else [])


def read_both(path):
    return (binary_answer([Z3, f'-T:{LIMIT_S}', path]),
            binary_answer([BITWUZLA, '-t', str(LIMIT_S * 1000), *SELF_CHECK, path]))


EQUIV = r'''
import sys, z3
a = z3.parse_smt2_file(sys.argv[1]); b = z3.parse_smt2_file(sys.argv[2])
s = z3.Solver(); s.set("timeout", int(sys.argv[3]) * 1000)
s.add(z3.Not(z3.And(list(a)) == z3.And(list(b))))
r = s.check()
print("SAME" if r == z3.unsat else "DIFFERENT" if r == z3.sat else "UNDECIDED")
'''


def equivalence(bw, zf):
    text, timed_out = run([sys.executable, '-c', EQUIV, bw, zf, str(LIMIT_S)],
                          LIMIT_S * 3, env=dict(os.environ, PYTHONPATH=Z3_PY))
    if timed_out:
        return 'UNDECIDED'
    m = re.search(r'^(SAME|DIFFERENT|UNDECIDED)$', text, re.M)
    return m.group(1) if m else 'UNCHECKED: ' + text.strip().splitlines()[-1][:200] if text.strip() else 'UNCHECKED'


def quantified(path):
    t = open(path).read()
    return '(forall' in t or '(exists' in t


failures = []

# -- E1: the examples -----------------------------------------------------------
mwe = os.path.join(S, 'mwe')
e1 = {'ok': 0, 'bad': 0}
for f in sorted(os.listdir(mwe)):
    if not f.endswith('.c') or os.environ.get('SKIP_EXAMPLES') == '1':
        continue
    src = open(os.path.join(mwe, f)).read()
    m = re.search(r'Expected: (sat|unsat)', src)
    if not m:
        continue
    flags = (re.search(r'^// Flags: (.*)$', src, re.M) or [None, ''])[1].split()
    smt = os.path.join(out, 'examples', f[:-2] + '.smt2')
    os.makedirs(os.path.dirname(smt), exist_ok=True)
    if os.path.exists(smt):
        os.remove(smt)
    # Incremental BMC has no single formula. Check the refusal, then
    # export a conventional unrolling of the same example for E1.
    inc = re.search(r'^// Command: bpf-inc --horn-bmc-inc-bound=(\d+)$', src, re.M)
    if inc:
        text, timed_out = run(['sea', 'bpf-inc', '-m64', '--bmc=opsem', *flags,
                               '--horn-bmc-solver=smt-bw', '--horn-bmc-inc-bound=' + inc[1],
                               '-o', smt, os.path.join(mwe, f)], 600, env=env)
        if (timed_out or os.path.exists(smt) or 'no single SMT-LIB formula' not in text
                or re.findall(r'^(sat|unsat|unknown)$', text, re.M) != [m[1]]):
            failures.append('incremental export: ' + f)
        flags.append('--bound=' + inc[1])
    text, _ = run(['sea', 'bpf', '-m64', '--bmc=opsem', *flags,
                   f'--temp-dir={os.path.join(out, "examples", f[:-2] + ".tmp")}',
                   '--horn-bmc-solver=smt-bw', '-o', smt, os.path.join(mwe, f)],
                  600, env=env)
    inproc = (re.findall(r'^(sat|unsat|unknown)$', text, re.M) or ['none'])[-1]
    if not os.path.exists(smt):
        z, b = 'no file', 'no file'
    else:
        z, b = read_both(smt)
    lam = os.path.exists(smt) and 'lambda' in open(smt).read()
    ok = inproc == m.group(1) and z == m.group(1) and b == m.group(1) and not lam
    e1['ok' if ok else 'bad'] += 1
    print(f'EXAMPLE {"OK" if ok else "BAD"} {f} {" ".join(flags)}: expected {m.group(1)}, '
          f'in-process {inproc}, z3 {z}, bitwuzla {b}{", has lambda" if lam else ""}')
if e1['bad']:
    failures.append('E1')

# -- E2, E3: every RUN line of opsem and opsem2 ---------------------------------
suites = {'opsem': {'smt-z3': os.path.join(testdir, 'opsem'),
                    'smt-bw': os.path.join(testdir, 'opsem')},
          'opsem2': {'smt-z3': os.path.join(litdir, 'opsem2-patched'),
                     'smt-bw': os.path.join(litdir, 'opsem2-patched')}}
if os.environ.get('SUITES'):
    suites = {}
    for entry in os.environ['SUITES'].split():
        name, zdir, bdir = entry.split(':')
        suites[name] = {'smt-z3': zdir, 'smt-bw': bdir}
answers = {}  # -- (solver, name#k) -> in-process answer
for suite, tdirs in suites.items():
    for solver in ('smt-z3', 'smt-bw'):
        tdir = tdirs[solver]
        files = os.path.join(out, solver)
        os.makedirs(files, exist_ok=True)
        log = os.path.join(out, f'answers-{suite}-{solver}.txt')
        text, _ = run(['python3', '-I', os.path.join(S, 'rerun_lit_tests.py'),
                       os.path.join(litdir, f'{suite}-{solver}.log'), tdir,
                       'PASS|FAIL|XFAIL|XPASS'], 4 * 3600,
                      env=dict(env, EXTRA_OPTS=f'-o {files}/{suite}_{{log}}.smt2',
                               # -- the suites (bmc) also have lines that do not
                               # -- run BMC with a solver; -o means else there
                               **({'SOLVER_RUNS_ONLY': '1'} if os.environ.get('SUITES') else {})))
        open(log, 'w').write(text)
        for m in re.finditer(r'^\S+\s+rc=\S+ ans=\[([^\]]*)\] expect=\S.*? (\S+#\d+) ::', text, re.M):
            ans = re.findall(r"'(\w+)'", m.group(1))
            answers[(solver, f'{suite}_{m.group(2).replace("/", "_")}')] = ans[-1] if ans else 'none'

names = sorted(n for (s, n) in answers if s == 'smt-bw')


def check(name):
    bw = os.path.join(out, 'smt-bw', name + '.smt2')
    zf = os.path.join(out, 'smt-z3', name + '.smt2')
    inproc = answers[('smt-bw', name)]
    if not os.path.exists(bw):
        return name, inproc, 'NO-FILE', None, None, None, False
    text = open(bw).read()
    if not text.strip():
        return name, inproc, 'EMPTY', None, None, None, False
    if text.startswith(NO_FORMULA):
        return name, inproc, 'NO-FORMULA', None, None, None, False
    lam = 'lambda' in text
    z, b = read_both(bw)
    if os.environ.get('SKIP_EQUIV') == '1':
        eq = 'SKIPPED'
    else:
        eq = equivalence(bw, zf) if os.path.exists(zf) else 'UNCHECKED: no smt-z3 file'
    return name, inproc, 'FORMULA', z, b, eq, lam


with ThreadPoolExecutor(max_workers=int(os.environ.get('JOBS', '4'))) as pool:
    results = list(pool.map(check, names))

c = {k: 0 for k in ('files', 'no_file', 'no_file_answered', 'empty', 'empty_answered',
                    'SKIPPED', 'no_formula', 'no_formula_answered', 'lambda',
                    'z3_same', 'z3_diff', 'z3_open', 'z3_error',
                    'bw_same', 'bw_diff', 'bw_open', 'bw_error',
                    'SAME', 'DIFFERENT', 'UNDECIDED', 'UNDECIDED_PLAIN', 'UNCHECKED')}
for name, inproc, kind, z, b, eq, lam in results:
    if kind in ('NO-FILE', 'EMPTY'):
        key = 'no_file' if kind == 'NO-FILE' else 'empty'
        c[key] += 1
        # -- right only when no solver ran
        if inproc != 'none':
            c[key + '_answered'] += 1
        print(f'{kind} {name}: in-process {inproc}')
        continue
    if kind == 'NO-FORMULA':
        c['no_formula'] += 1
        # -- written only when an assertion could not be encoded: then the
        # -- in-process answer must be unknown too
        if inproc in ('sat', 'unsat'):
            c['no_formula_answered'] += 1
        print(f'NO-FORMULA {name}: in-process {inproc}')
        continue
    c['files'] += 1
    c['lambda'] += lam
    for tag, a in (('z3', z), ('bw', b)):
        if a.startswith('error'):
            c[tag + '_error'] += 1
        elif a in ('unknown', 'timeout') or inproc not in ('sat', 'unsat'):
            c[tag + '_open'] += 1
        elif a == inproc:
            c[tag + '_same'] += 1
        else:
            c[tag + '_diff'] += 1
    v = eq.split(':')[0]
    c[v] += 1
    bw = os.path.join(out, 'smt-bw', name + '.smt2')
    if v == 'UNDECIDED' and not quantified(bw):
        c['UNDECIDED_PLAIN'] += 1
    print(f'FILE {name}: in-process {inproc}, z3 {z}, bitwuzla {b}, equal to smt-z3: {eq}'
          f'{", has lambda" if lam else ""}')

print(f'SMTLIB examples: {e1["ok"]} OK, {e1["bad"]} not')
print(f'SMTLIB files: {len(results)} RUN lines, {c["files"]} with a formula, '
      f'{c["no_formula"]} with none (an assertion not encoded; {c["no_formula_answered"]} '
      f'of them answered in-process), {c["no_file"]} no file and {c["empty"]} empty '
      f'({c["no_file_answered"] + c["empty_answered"]} of them after a solver answered), '
      f'{c["lambda"]} with lambda')
print(f'SMTLIB read: z3 {c["z3_same"]} same, {c["z3_diff"]} different, {c["z3_open"]} '
      f'open, {c["z3_error"]} errors; bitwuzla {c["bw_same"]} same, {c["bw_diff"]} '
      f'different, {c["bw_open"]} open, {c["bw_error"]} errors')
print(f'SMTLIB equal to smt-z3: {c["SAME"]} same, {c["DIFFERENT"]} different, '
      f'{c["UNDECIDED"]} undecided ({c["UNDECIDED_PLAIN"]} without a quantifier), '
      f'{c["UNCHECKED"]} unchecked, {c["SKIPPED"]} not compared')
if (c['no_file_answered'] or c['empty_answered'] or c['no_formula_answered'] or c['lambda']
        or c['z3_diff'] or c['bw_diff']
        or c['z3_error'] or c['bw_error'] or c['DIFFERENT'] or c['UNDECIDED_PLAIN']
        or c['UNCHECKED']):
    failures.append('E2/E3')
if not results:
    failures.append('no RUN lines')
for suite in suites:
    n = sum(1 for (s, nm) in answers if s == 'smt-bw' and nm.startswith(suite + '_'))
    print(f'SMTLIB suite {suite}: {n} RUN lines')
    if n == 0:
        failures.append(f'no RUN lines from {suite}')
print('SMTLIB ' + ('PASS' if not failures else 'FAIL: ' + ', '.join(failures)))
sys.exit(1 if failures else 0)
