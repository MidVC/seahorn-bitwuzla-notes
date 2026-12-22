#!/usr/bin/env python3
# Rerun every seahorn/sea command (RUN line) of every test with a given lit
# status in a lit -a log; report the solver answer, the expected answer from
# the CHECK lines, and why Bitwuzla answered unknown. The k-th command of a
# test is reported as TEST#k (since plan 1.7; before, only the first ran).
# Usage: python3 -I scratch/rerun_lit_tests.py LOG TESTDIR [STATUS-REGEX]
#   STATUS-REGEX defaults to FAIL; e.g. "PASS|XFAIL" for the passes.
# EXTRA_OPTS, if set, is added to each seahorn/sea command (e.g. the formula
# check, with a log file per command: {log} in it becomes TEST#k).
# REPORTS=1 also prints, after each command's line, `REPORTS TEST#k :: [..]`:
# opsem's vacuity and assertion report lines (plan 2.3), in order, each
# as `vacuity passed (sat) FILE:LINE]`, FILE without its directory.
# BIN_DIR, if set, runs `sea`/`seahorn` from that directory instead of the
# one in the log (plan 2.3: the same RUN lines on an older install).
# ONLY_TESTS, a regex, reruns only the tests whose name it matches (plan
# 2.3's quick mode).
# The test directory is resolved with realpath, as lit prints it: under
# macOS's /var -> /private/var, abspath would match no line lit ran
# (2026-12-01: every expansion unknown in a temporary directory).
# SAVE_OUTPUT=DIR also writes each command's output (stdout, then stderr)
# to DIR/TEST#k.out, TEST with / as _ (plan 3.3: the printed cores).
# SOLVER_RUNS_ONLY=1 keeps only the commands that run BMC with a solver
# (--horn-bmc-solver=..., not --horn-bmc-engine=sea-mlir): since upstream's
# 2026-11 tests, bmc also has `sea pp`, `sea pf` and sea-mlir export lines,
# where -o or the formula check would mean something else or nothing.
# lit stops a test at its first failing RUN line, so the log lacks the later
# ones. Those are expanded here from the test's RUN lines, with each %token's
# expansion learned from the lines lit did run (lit prints each expanded RUN
# line). The learned expansions must reproduce every line lit ran, exactly;
# a line that cannot be expanded is reported as CANNOT-EXPAND, and the test's
# later lines are left out, so the comparison shows them as missing.
import collections, json, os, re, shlex, signal, subprocess, sys, tempfile
log, testdir = sys.argv[1], sys.argv[2]
text = open(log).read()
blocks = re.split(r'^(?=(?:PASS|FAIL|XFAIL|XPASS|UNSUPPORTED): )', text, flags=re.M)
summary = collections.Counter()
TOKEN = re.compile(r'%[A-Za-z_]+')
# -- plan 2.3: reportDoAssert's lines (BvOpSem2.cc), without the colour codes,
# -- the "(BvOpSem2.cc:N)" suffix of debug builds and the file's directory
REPORT = re.compile(r'^(?:Info|Error): ((?:vacuity|assertion) (?:passed|failed) '
                    r'\((?:sat|unsat|unknown)\)) (.*?)(?: \([\w.+-]+:\d+\))?$', re.M)
ANSI = re.compile(r'\x1b\[[0-9;]*m')


def reports(out):
    """opsem's vacuity/assertion report lines of one run's output, in order"""
    return [f'{what} {os.path.basename(where)}'
            for what, where in REPORT.findall(ANSI.sub('', out))]


def solver_run(cmd):
    """a BMC run with a solver: --horn-bmc-solver=..., not the sea-mlir engine"""
    return '--horn-bmc-solver=' in cmd and '--horn-bmc-engine=sea-mlir' not in cmd


def run_lines(src):
    """The RUN lines of a test: [(line number, text)], continuations joined"""
    out, cont = [], None
    for i, line in enumerate(src.splitlines(), 1):
        m = re.search(r'RUN:(.*)$', line)
        if not m:
            continue
        t = m.group(1).strip()
        if cont is not None:
            out[-1] = (out[-1][0], out[-1][1] + ' ' + t.rstrip('\\').strip())
        else:
            out.append((i, t.rstrip('\\').strip()))
        cont = True if t.endswith('\\') else None
    return out


def ran(b):
    """{line number: (expanded RUN line, [executed seahorn/sea commands])}"""
    out = {}
    for m in re.finditer(r'^# RUN: at line (\d+)\n(.*)\n((?:# executed command: .*\n|# [|.`].*\n)*)',
                         b, flags=re.M):
        cmds = [c for c in re.findall(r'^# executed command: (.*)$', m.group(3), flags=re.M)
                if re.search(r'/bin/(seahorn|sea) ', c)]
        out[int(m.group(1))] = (m.group(2), cmds)
    return out


def expand(template, subst, path):
    """The template with every %token replaced, or None if one is unknown"""
    def one(m):
        t = m.group(0)
        if t == '%s':
            return path
        if t not in subst or subst[t] is None:
            raise KeyError(t)
        return subst[t]
    try:
        return TOKEN.sub(one, template)
    except KeyError:
        return None


def first_stage(expanded):
    """argv of the first command of an expanded RUN line, or None"""
    try:
        argv = shlex.split(expanded)
    except ValueError:
        return None
    if '|' in argv:
        argv = argv[:argv.index('|')]
    argv = [a for a in argv if a != '2>&1']
    return None if any('>' in a or '<' in a for a in argv) else argv


# -- learn each %token's expansion from every RUN line lit ran
subst, learned_from = {}, collections.Counter()
for b in blocks:
    m = re.match(r'(?:PASS|FAIL|XFAIL|XPASS): \S+ :: (\S+)', b)
    if not m: continue
    name = m.group(1)
    path = os.path.join(os.path.realpath(testdir), name)
    lines = dict(run_lines(open(path).read()))
    for n, (expanded, _) in ran(b).items():
        if n not in lines: continue
        parts, groups, seen = [], {}, {}
        for i, piece in enumerate(re.split(r'(%[A-Za-z_]+)', lines[n])):
            if i % 2 == 0:
                parts.append(re.escape(piece))
            elif piece == '%s':
                parts.append(re.escape(path))
            elif piece in seen:
                parts.append(f'(?P={seen[piece]})')
            else:
                seen[piece] = f'g{len(seen)}'
                parts.append(f'(?P<{seen[piece]}>.*?)')
        mm = re.fullmatch(''.join(parts), expanded)
        if not mm: continue
        for t, g in seen.items():
            v = mm.group(g)
            if subst.get(t, v) != v:
                subst[t] = None  # -- two different expansions: unusable
            elif t not in subst:
                subst[t] = v
# -- the learned expansions must reproduce every line lit ran
checked = mismatched = 0
for b in blocks:
    m = re.match(r'(?:PASS|FAIL|XFAIL|XPASS): \S+ :: (\S+)', b)
    if not m: continue
    path = os.path.join(os.path.realpath(testdir), m.group(1))
    lines = dict(run_lines(open(path).read()))
    for n, (expanded, cmds) in ran(b).items():
        e = expand(lines.get(n, ''), subst, path)
        checked += 1
        if e != expanded or (cmds and first_stage(e) != shlex.split(cmds[0])):
            mismatched += 1
            print(f'SUBST-MISMATCH {m.group(1)} line {n}: {e!r} != {expanded!r}')
expanded_lines = 0

for b in blocks:
    m = re.match(r'(?:' + (sys.argv[3] if len(sys.argv) > 3 else 'FAIL') + r'): \S+ :: (\S+)', b)
    if not m: continue
    name = m.group(1)
    if os.environ.get('ONLY_TESTS') and not re.search(os.environ['ONLY_TESTS'], name):
        continue
    path = os.path.join(os.path.realpath(testdir), name)
    src = open(path).read()
    done = ran(b)
    cmds = []
    for n, template in run_lines(src):
        if n in done:
            cmds += done[n][1]
            continue
        # -- lit did not run this line (an earlier one failed): expand it
        argv = first_stage(expand(template, subst, path) or '') if not mismatched else None
        if argv is None:
            summary['CANNOT-EXPAND'] += 1
            print(f'CANNOT-EXPAND {name} line {n} :: {template}')
            break
        if argv and re.search(r'/bin/(seahorn|sea)$', argv[0]):
            expanded_lines += 1
            cmds.append(shlex.join(argv))
    expect = sorted(set(re.findall(r'CHECK[^:]*:\s*\{\{\^?(sat|unsat|unknown)\$?\}\}', src)))
    if os.environ.get('SOLVER_RUNS_ONLY') == '1':
        cmds = [c for c in cmds if solver_run(c)]
    for k, c in enumerate(cmds, 1):
        argv = shlex.split(c)
        if os.environ.get('BIN_DIR'):
            argv[0] = os.path.join(os.environ['BIN_DIR'], os.path.basename(argv[0]))
        extra = os.environ.get('EXTRA_OPTS', '')
        if extra:
            argv += shlex.split(extra.replace('{log}', f'{name.replace("/", "_")}#{k}'))
        with tempfile.TemporaryDirectory() as d:
            # -- in a session of its own, so that a timeout kills seahorn
            # -- too, not only the sea wrapper above it (plan 3.3 review: the
            # -- grandchild kept running, and its memory with it)
            p = subprocess.Popen(argv, cwd=d, stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, text=True,
                                 start_new_session=True)
            try:
                so, se = p.communicate(timeout=120)
                out, rc = so + se, p.returncode
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL)
                p.communicate()
                out, rc = '', 'TIMEOUT'
        if os.environ.get('SAVE_OUTPUT'):
            os.makedirs(os.environ['SAVE_OUTPUT'], exist_ok=True)
            with open(os.path.join(os.environ['SAVE_OUTPUT'],
                                   f'{name.replace("/", "_")}#{k}.out'), 'w') as f:
                f.write(out)
        ans = re.findall(r'^(sat|unsat|unknown)$', out, flags=re.M)
        # -- (plan 2.1: Bitwuzla's own warning, the reason for the
        # -- constant-array unknowns, as in calloc.01/02)
        why = re.findall(r'(\[bzla\] warning: Equality over constant arrays not fully supported yet|operator not supported by Bitwuzla adapter yet: \w+|sort not supported by Bitwuzla adapter yet|term not supported by Bitwuzla adapter yet|uninterpreted functions are not supported|Bitwuzla has no [\w ]+|Bitwuzla rejects[^\n]{0,80}|Bitwuzla adapter: \w+ [^\n]*?is not supported yet|Bitwuzla check failed[^\n]*)', out)
        verdict = ('OK-unknown' if ans == ['unknown'] else
                   'STUB' if any('adapter:' in w for w in why) else
                   'WRONG?' if ans and expect and ans[-1] not in expect else 'OTHER')
        summary[verdict] += 1
        print(f'{verdict:10} rc={rc} ans={ans} expect={expect} {name}#{k} :: {why[:1]}')
        if os.environ.get('REPORTS') == '1':
            print(f'REPORTS {name}#{k} :: {json.dumps(reports(out))}')
print(dict(summary))
print(f'RUN lines lit did not run, expanded: {expanded_lines}; expansions checked '
      f'on {checked} lines lit ran, {mismatched} mismatched')
