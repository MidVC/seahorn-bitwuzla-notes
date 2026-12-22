#!/usr/bin/env python3
"""Judge scratch/run_inc.sh's results: incremental BMC hand runs (plan 3.8,
criterion I4 of the journal entry
research-notes/journal/2026-12/2026-12-17-step-3.8-incremental-bmc.md).

Usage: python3 -I scratch/check_inc.py DIR

Expected, for each run in DIR/hand (NAME.log, NAME.check):
  - with smt-bw and smt-z3, in both modes (push, assume):
    fail_at3: sat, "sat at bound 3 (the loop head visited 3 times)";
    fail_after2: sat at bound 2; safe_short: unsat "for every bound",
    INC-END complete; safe_forever: unsat "within 8 visits", INC-END
    bounded at 8; noloop_sat / noloop_unsat: sat / unsat, "(no loop)", one
    INC line (bound 0), and sea bpf's answer is the same;
  - every check file: INC lines for bounds 0, 1, ... in order, each with
    the same incremental and restarted answer (unless one is unknown), no
    INC-DIFF, and a last line INC-END with the printed answer and bound;
  - with each solver: twoloops and nested answer unknown with the warning
    "2 loop heads"; hard (2 s limit) answers unknown at bound 1, its INC 1
    line unknown after 1.9 to 4 s; safe_short with --log=bmc_core or
    --log=bmc_itp answers unsat with the warning and prints no CORE or ITP
    block; fail_at3 with --cex: sat, a trace, and the harness run by `sea
    cex` reaches the error;
  - the direct z3 engine, path BMC and the vacuity checks: unknown with
    their warning; --horn-bw-write-cnf: the warning, sat, and no CNF file;
    without the bound, fail_after2 gets the "still has a loop" warning;
    sea bnd-smt with the bound: the "stops before solving" warning and no
    answer; K = 2 on fail_at3: unsat "within 2 visits", INC-END bounded;
    a check file with a line: that line kept, then the run's lines; a
    check file that cannot be opened: the error, and the answer (sat);
  - the two stack-allocation probes and tracking changes give unknown,
    completeness is checked at exactly K, and invalid drivers give no answer;
  - every valid command exits 0; no run prints the confirmation error ("a fresh check
    of that bound answered"); the memory guard ran and killed nothing.
Then negative controls: doctored copies of the data, each of which must add
a problem. Prints "INC ..." lines, then INC PASS or INC FAIL (exit 1).
"""
import os
import re
import shutil
import sys
import tempfile

DIR = sys.argv[1] if len(sys.argv) > 1 else '.'
ANSI = re.compile(r'\x1b\[[0-9;]*m')
INC = re.compile(r'^INC (\d+) (\S+) (\S+) (\d+) (\d+)$')
END = re.compile(r'^INC-END (\S+) (\d+) (complete|bounded)$')
SOLVERS = ('smt-bw', 'smt-z3')
MODES = ('push', 'assume')


def read(path):
    try:
        with open(path, errors='replace') as f:
            return ANSI.sub('', f.read())
    except OSError:
        return None


def run_of(d, name):
    """(answer, rc, incremental-BMC line, log text) of DIR/hand/NAME.log"""
    text = read(os.path.join(d, 'hand', f'{name}.log'))
    if text is None:
        return None
    ans = re.findall(r'^(sat|unsat|unknown)$', text, re.M)
    rc = re.findall(r'^rc (\d+)$', text, re.M)
    inc = re.findall(r'^incremental BMC: (.*)$', text, re.M)
    return (ans[-1] if ans else 'none', rc[-1] if rc else 'none',
            inc[-1] if inc else '', text)


def check_file(d, name, answer, problems, bound=None, kind=None, prefix=''):
    """The check file of NAME: INC lines 0.. in order, the two answers
    equal where both are decided, no INC-DIFF, INC-END ANSWER [BOUND]
    [KIND] last; prefix: text it must start with. The INC lines."""
    text = read(os.path.join(d, 'hand', f'{name}.check'))
    if text is None:
        problems.append(f'{name}: no check file')
        return []
    if not text.startswith(prefix):
        problems.append(f'{name}: the check file does not start with {prefix!r}')
        return []
    lines = [l for l in text[len(prefix):].split('\n') if l]
    incs = []
    for i, l in enumerate(lines[:-1]):
        m = INC.match(l)
        if not m:
            problems.append(f'{name}: unexpected check line {l!r}')
            continue
        incs.append(m.groups())
        if int(m.group(1)) != len(incs) - 1:
            problems.append(f'{name}: INC line for bound {m.group(1)}, expected '
                            f'{len(incs) - 1}')
        a, b = m.group(2), m.group(3)
        if a != b and 'unknown' not in (a, b):
            problems.append(f'{name}: bound {m.group(1)}: incremental {a}, restarted {b}')
    if 'INC-DIFF' in text:
        problems.append(f'{name}: INC-DIFF in the check file')
    m = END.match(lines[-1]) if lines else None
    if not m:
        problems.append(f'{name}: the check file does not end with INC-END')
        return incs
    if m.group(1) != answer:
        problems.append(f'{name}: INC-END {m.group(1)}, printed {answer}')
    if bound is not None and int(m.group(2)) != bound:
        problems.append(f'{name}: INC-END bound {m.group(2)}, expected {bound}')
    if kind is not None and m.group(3) != kind:
        problems.append(f'{name}: INC-END {m.group(3)}, expected {kind}')
    if incs and m.group(1) in ('sat', 'unsat') and incs[-1][1] != m.group(1):
        problems.append(f'{name}: the last INC line says {incs[-1][1]}')
    return incs


def judge(d):
    problems, info = [], []
    guard = read(os.path.join(d, 'memguard.log'))
    if guard is None:
        problems.append('no memguard.log: the memory guard did not run')
    else:
        for line in [l for l in guard.split('\n') if l.startswith('KILLED')][:5]:
            problems.append('memory guard: ' + line[:200])
    hand = os.path.join(d, 'hand')
    names = sorted(f[:-4] for f in os.listdir(hand) if f.endswith('.log')) \
        if os.path.isdir(hand) else []
    if not names:
        problems.append('no hand runs')
    for n in names:
        r = run_of(d, n)
        expected_rc = '2' if n.startswith('driver-') else '0'
        if r[1] != expected_rc:
            problems.append(f'{n}: exit {r[1]}, expected {expected_rc}')
        if 'a fresh check of that bound answered' in r[3]:
            problems.append(f'{n}: the confirmation of a sat failed')

    def expect(name, answer, inc=None, warn=None, check=True, bound=None, kind=None,
               no=(), prefix=''):
        r = run_of(d, name)
        if r is None:
            problems.append(f'{name}: no log')
            return None
        if r[0] != answer:
            problems.append(f'{name}: {r[0]}, expected {answer}')
        if inc is not None and not re.fullmatch(inc, r[2]):
            problems.append(f'{name}: incremental line {r[2]!r}, expected {inc!r}')
        if warn is not None and warn not in r[3]:
            problems.append(f'{name}: no warning {warn!r}')
        for x in no:
            if x in r[3]:
                problems.append(f'{name}: {x!r} in the output')
        incs = []
        if check:
            incs = check_file(d, name, answer, problems, bound, kind, prefix)
        elif os.path.exists(os.path.join(d, 'hand', f'{name}.check')):
            problems.append(f'{name}: a check file')
        return r, incs

    runs = 0
    for s in SOLVERS:
        for m in MODES:
            t = f'{s}-{m}'
            expect(f'fail_at3-{t}', 'sat', r'sat at bound 3 \(the loop head visited 3 times\)',
                   bound=3)
            expect(f'fail_after2-{t}', 'sat',
                   r'sat at bound 2 \(the loop head visited 2 times\)', bound=2)
            expect(f'safe_short-{t}', 'unsat',
                   r'unsat for every bound \(the loop head cannot be visited \d+ times\)',
                   kind='complete')
            got = expect(f'safe_forever-{t}', 'unsat',
                         r'unsat within 8 visits of the loop head', bound=8, kind='bounded')
            if got and len(got[1]) != 9:
                problems.append(f'safe_forever-{t}: {len(got[1])} INC lines, expected 9')
            for f, a, what in (('noloop_sat', 'sat', r'sat at bound 0 \(no loop\)'),
                               ('noloop_unsat', 'unsat',
                                r'unsat for every bound \(no loop\)')):
                got = expect(f'{f}-{t}', a, what, bound=0,
                             kind='complete' if a == 'unsat' else None)
                if got and len(got[1]) != 1:
                    problems.append(f'{f}-{t}: {len(got[1])} INC lines, expected 1')
                b = run_of(d, f'{f}-{s}-bpf')
                if b is None or b[0] != a:
                    problems.append(f'{f}-{s}-bpf: sea bpf answered '
                                    f'{b[0] if b else "nothing"}, not {a}')
            for f in ('p2_alloca', 'p10_alloca_loop', 'tracking'):
                reason = 'unsupported call on the loop exit' if f == 'tracking' else 'alloca on the loop exit'
                expect(f'{f}-{t}', 'unknown', warn=reason, bound=0, kind='bounded')
            got = expect(f'exact-{t}', 'unsat',
                         r'unsat for every bound \(the loop head cannot be visited 4 times\)',
                         bound=3, kind='complete')
            if got and len(got[1]) != 4:
                problems.append(f'exact-{t}: expected exactly four exits including bound zero')
            expect(f'rotated-{t}', 'sat', bound=3)
            runs += 11
        for f in ('twoloops', 'nested'):
            expect(f'{f}-{s}', 'unknown',
                   warn='2 loop heads; only one loop is supported', bound=0, kind='bounded')
        got = expect(f'hard-{s}', 'unknown', r'unknown at bound 1', bound=1)
        if got and len(got[1]) >= 2:
            ms = int(got[1][1][3])
            if got[1][1][1] != 'unknown' or not 1900 <= ms <= 4000:
                problems.append(f'hard-{s}: bound 1 {got[1][1][1]} after {ms} ms, '
                                'expected unknown after 1.9 to 4 s')
        elif got:
            problems.append(f'hard-{s}: no INC line for bound 1')
        extras = 'no unsat core, interpolants or bit-blasted files'
        expect(f'core-{s}', 'unsat', warn=extras, kind='complete',
               no=('CORE BEGIN', 'no unsat core:'))
        expect(f'itp-{s}', 'unsat', warn=extras, kind='complete', no=('ITP BEGIN',))
        for tag in ('core', 'itp'):
            log = read(os.path.join(hand, f'{tag}-{s}.extra')) or ''
            if not log.startswith('NO-' + tag.upper() + ' 0 ms '):
                problems.append(f'{tag}-{s}: missing refusal log')
        got = expect(f'cex-{s}', 'sat', r'sat at bound 3 \(the loop head visited 3 times\)',
                     bound=3)
        if got and not re.search(r'^Trace', got[0][3], re.M):
            problems.append(f'cex-{s}: no trace')
        rr = read(os.path.join(d, 'hand', f'cex-{s}-run.log'))
        if rr is None or 'Running executable counterexample' not in rr or \
                '__VERIFIER_error was executed' not in rr:
            problems.append(f'cex-{s}: the harness did not reach the error')
        runs += 6
    expect('z3engine', 'unknown', warn='the direct z3 engine is not supported', bound=0)
    expect('yices', 'unknown', warn='smt-y2 is not supported', bound=0)
    expect('maxbound', 'sat', bound=3)
    for tag in ('calls', 'count'):
        expect(tag, 'unknown', warn='unsupported call on the loop exit', bound=0)
    expect('vector', 'unknown', warn='vector or i1 intrinsic', bound=0)
    expect('max', 'sat', bound=2)
    expect('latches', 'unsat', kind='complete')
    expect('branch', 'unsat', bound=4, kind='bounded')
    expect('legacy-loop', 'unknown', warn='legacy opsem cannot isolate loop PHIs', bound=0)
    for tag in ('horn-bmc-coi', 'horn-vcgen-only-dataflow'):
        expect(tag, 'unknown', warn='can omit branch conditions', bound=0)
    for tag in ('mlir', 'no-bmc'):
        expect(tag, 'unknown', warn='requires mono BMC', check=False)
    expect('alias', 'unknown', warn='distinct output paths', check=False)
    expect('standalone', 'sat', check=False, no=('Analyzed Function:',))
    if '__VERIFIER_error was executed' not in (read(os.path.join(hand, 'standalone-run.log')) or ''):
        problems.append('standalone: --cex without trace logging did not replay')
    for path in ('same.ll', 'ignored.smt2'):
        if read(os.path.join(hand, path)) != 'keep\n':
            problems.append(f'{path}: overwritten')
    for name, expected in (('standalone', True), ('noloop_sat-smt-bw-bpf', False)):
        t = read(os.path.join(hand, name + '.log')) or ''
        if ('--unswitch-threshold=0' in t) != expected:
            problems.append(f'{name}: wrong optimizer settings')
    expect('path', 'unknown', warn='path BMC is not supported', bound=0)
    expect('vacuity', 'unknown', warn="opsem's vacuity checks", bound=0)
    expect('cnf', 'sat', warn='no unsat core, interpolants or bit-blasted files', bound=3)
    if os.path.exists(os.path.join(d, 'hand', 'cnf.cnf')):
        problems.append('cnf: a CNF file was written')
    for tag in ('cnf', 'maxbound'):
        if not re.search(r'^NO-CNF .*\nNO-AIG ', read(os.path.join(hand, tag + '.extra')) or ''):
            problems.append(f'{tag}: missing refusal log')
    if 'no single SMT-LIB formula' not in (read(os.path.join(hand, 'cnf.log')) or ''):
        problems.append('cnf: no warning about -o')
    for k in ('missing', '0', '-1', 'invalid', '4294967296', 'cut'):
        expect('driver-' + k, 'none', warn='--horn-bmc-inc-bound', check=False)
    expect('plain', 'unsat', warn='still has a loop (head', check=False)
    for s in SOLVERS:
        expect(f'legacy-{s}', 'unsat', check=False)
    r = run_of(d, 'nosolve')
    if r is None or r[0] != 'none' or 'SeaHorn stops before solving' not in r[3]:
        problems.append('nosolve: an answer, or no "stops before solving" warning')
    expect('bound2', 'unsat', r'unsat within 2 visits of the loop head', bound=2,
           kind='bounded')
    expect('append', 'unsat', kind='complete', prefix='earlier line\n')
    expect('noopen', 'sat', warn='cannot open', check=False)
    runs += 30 + len(SOLVERS)
    info.append(f'{len(names)} hand runs ({runs} judged against expectations)')
    return problems, info


DELETE = object()


def doctored(d, rel, old, new, count=1):
    """a copy of d with old replaced by new in rel (count times; 0: all).
    old may instead be a function from the text to the doctored text, None
    to create rel with new as its text, or DELETE to remove rel"""
    tmp = tempfile.mkdtemp(prefix='inc-control-')
    dst = os.path.join(tmp, 'd')
    shutil.copytree(d, dst, ignore=shutil.ignore_patterns('*.exe', '*.dSYM'))
    p = os.path.join(dst, rel)
    text = read(p)
    if old is DELETE:
        if text is None:
            shutil.rmtree(tmp)
            return None
        os.remove(p)
        return tmp, dst
    if old is None:
        new_text = new if text is None else None
    elif callable(old):
        new_text = old(text) if text is not None else None
    elif text is not None and old in text:
        new_text = text.replace(old, new, count if count else -1)
    else:
        new_text = None
    if new_text is None or new_text == text:
        shutil.rmtree(tmp)
        return None
    with open(p, 'w') as f:
        f.write(new_text)
    return tmp, dst


def drop_line(pattern):
    return lambda t: re.sub(r'^.*' + pattern + r'.*\n', '', t, flags=re.M)


def main():
    problems, info = judge(DIR)
    for line in info:
        print('INC ' + line)
    for p in problems:
        print('PROBLEM ' + p)
    h = 'hand/'
    controls = [
        ('allocation accepted', h + 'p2_alloca-smt-bw-push.log', '\nunknown\n', '\nunsat\n'),
        ('tracking accepted', h + 'tracking-smt-z3-assume.log', '\nunknown\n', '\nunsat\n'),
        ('visit K+1 not checked', h + 'exact-smt-bw-assume.check', 'complete', 'bounded'),
        ('missing bound accepted', h + 'driver-missing.log', 'rc 2', 'rc 0'),
        ('cut loops called complete', h + 'driver-cut.log', lambda t: t + 'unsat\n', None),
        ('sat at another bound', h + 'fail_at3-smt-bw-push.log', 'sat at bound 3', 'sat at bound 2'),
        ('a wrong answer', h + 'safe_short-smt-bw-push.log', '\nunsat\n', '\nsat\n'),
        ('an INC-DIFF line', h + 'fail_after2-smt-z3-assume.check', lambda t: t + 'INC-DIFF 1\n', None),
        ('no INC-END', h + 'safe_forever-smt-bw-assume.check', drop_line('INC-END'), None),
        ('restarted differs', h + 'fail_at3-smt-z3-assume.check', 'INC 2 unsat unsat', 'INC 2 unsat sat'),
        ('a bound skipped', h + 'safe_forever-smt-z3-push.check', drop_line('^INC 4 '), None),
        ('bounded unsat called complete', h + 'safe_forever-smt-bw-push.check', 'bounded', 'complete'),
        ('complete unsat called bounded', h + 'safe_short-smt-z3-assume.check', 'complete', 'bounded'),
        ('sea bpf differs on a no-loop program', h + 'noloop_sat-smt-z3-bpf.log', '\nsat\n', '\nunsat\n'),
        ('a no-loop unsat called bounded', h + 'noloop_unsat-smt-bw-push.check',
         'complete', 'bounded'),
        ('the legacy opsem without memory', h + 'legacy-smt-bw.log', '\nunsat\n', '\nsat\n'),
        ('a no-loop program checked at bound 1', h + 'noloop_unsat-smt-bw-assume.check',
         'INC-END', 'INC 1 unsat unsat 0 0\nINC-END'),
        ('two loops answered', h + 'twoloops-smt-bw.log', '\nunknown\n', '\nunsat\n'),
        ('nested loops without the warning', h + 'nested-smt-z3.log', drop_line('loop heads'), None),
        ('the hard bound answered fast', h + 'hard-smt-bw.check',
         lambda t: re.sub(r'^INC 1 unknown unknown \d+', 'INC 1 unknown unknown 20', t, flags=re.M),
         None),
        ('the hard bound answered sat', h + 'hard-smt-z3.log', '\nunknown\n', '\nsat\n'),
        ('a core printed', h + 'core-smt-bw.log', lambda t: t + 'CORE BEGIN\nx\nCORE END\n', None),
        ('interpolants without the warning', h + 'itp-smt-z3.log',
         drop_line('no unsat core, interpolants'), None),
        ('the harness missed the error', h + 'cex-smt-bw-run.log',
         drop_line('__VERIFIER_error was executed'), None),
        ('no trace', h + 'cex-smt-z3.log', lambda t: re.sub(r'^Trace', 'Trc', t, flags=re.M), None),
        ('the z3 engine answered', h + 'z3engine.log', '\nunknown\n', '\nsat\n'),
        ('path BMC without the warning', h + 'path.log', drop_line('path BMC is not supported'), None),
        ('vacuity checks answered', h + 'vacuity.log', '\nunknown\n', '\nunsat\n'),
        ('a CNF file written', h + 'cnf.cnf', None, 'p cnf 1 1\n1 0\n'),
        ('plain BMC on a loop without the warning', h + 'plain.log', drop_line('still has a loop'),
         None),
        ('an answer without solving', h + 'nosolve.log', lambda t: t + 'sat\n', None),
        ('K = 2 called complete', h + 'bound2.check', 'bounded', 'complete'),
        ('the check file overwritten', h + 'append.check', 'earlier line\n', ''),
        ('no error for a check file that cannot be opened', h + 'noopen.log',
         drop_line('cannot open'), None),
        ('the confirmation failed', h + 'fail_at3-smt-bw-assume.log', lambda t: t +
         'Error: incremental BMC answered sat at bound 3, but a fresh check of that bound '
         'answered unsat; the answer is unknown\n', None),
        ('a run exited non-zero', h + 'fail_after2-smt-bw-push.log', 'rc 0', 'rc 1'),
        ('the memory guard killed a seahorn', 'memguard.log', lambda t:
         t + 'KILLED 1 3100 MB (per-process) seahorn x.ll\n', None),
        ('the memory guard did not run', 'memguard.log', DELETE, None),
    ]
    base = set(problems)
    caught = 0
    for c in controls:
        name, rel, old, new = c[:4]
        made = doctored(DIR, rel, old, new, c[4] if len(c) > 4 else 1)
        if made is None:
            print(f'INC control {name}: could not be made in {rel}: FAILED')
            continue
        tmp, dst = made
        p, _ = judge(dst)
        shutil.rmtree(tmp)
        if set(p) - base:
            caught += 1
            print(f'INC control {name}: FAILED (good)')
        else:
            print(f'INC control {name}: passed (BAD)')
    print(f'INC controls: {caught}/{len(controls)} failed as they should')
    ok = not problems and caught == len(controls)
    print('INC PASS' if ok else 'INC FAIL')
    sys.exit(0 if ok else 1)


main()
