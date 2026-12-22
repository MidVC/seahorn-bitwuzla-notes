#!/usr/bin/env python3
"""Judge scratch/run_localsearch.sh's results: local search (plan 3.2,
criteria L1 to L5 and L11 of the journal entry
research-notes/journal/2026-12/2026-12-01-step-3.2-local-search.md).

Usage: python3 -I scratch/check_localsearch.py DIR
  QUICK=1: only the part hand (what the planted bugs' runs make; no lit,
  traces or random part, and no negative controls for them).

P is --horn-bw-opt=bv-solver=prop (local search alone); Q is
bv-solver=preprop with prop-nprops=1 and prop-nupdates=1 (local search
gives up after at most one move: preprop's fallback to bit-blasting).

Parts:
  lit     (L2, L3) opsem and opsem2, every RUN line:
          - Q: each smt-bw answer equals the default smt-bw run's, and none
            is DIFFERENT from smt-z3's; the lit results equal the default
            smt-bw run's;
          - P: none DIFFERENT from smt-z3's (every RUN line compared: no
            category but SAME, BW-UNKNOWN and NO-ANSWER); at least one line
            smt-z3 answers unsat is unknown (local search ran); every RUN
            line answering unknown is in a test lit did not pass (FAIL or
            XFAIL);
          - both: every solving command carries the configuration's options;
            the rerun covers every RUN line smt-z3's does; under Q as many
            commands solve as in the default run (under P lit stops a test
            at its first failing RUN line, so fewer do; changed after the
            first run).
  hand    (L1, L2, L5, L11) the safe program prime_safe.c: unsat without P;
          unknown (exit 0) with P, and no --cex harness; the vacuity checks
          on smt-bw: no report line under P that the default run does not
          print, except "failed (unknown)", and at least one of those;
          --log=bw.opts: local search alone gets the budget
          (prop-nprops=10000, prop-nupdates=2000000) in each Bitwuzla
          solver; a 5 s time limit does not lift it (unknown in under 4 s
          of solving; added after the early review, which found this
          undocumented); with both limits set to 0 it runs to the limit
          (unknown after 4.8 to 6.0 s of solving, L5; criterion L5 said
          5.0, but BMC.solve is CPU time, a little under the wall-clock
          deadline: 4.99 s in the first run; 4.8 is the timeout row's bound
          since plan 2.2; changed after that run); the example
          mwe/localsearch.c answers sat under P, with a harness.
  traces  (L4) check_traces.py with P on the smt-bw runs: it passes; every
          smt-bw row is OK, KNOWN, PENDING or UNKNOWN (counted); every
          smt-bw run logged bv-solver=prop; at least one smt-bw row is sat.
  random  (L4) random_programs.py under P: it passes (0 wrong answers, every
          sat harness reaches the error, bounded excuses); every smt-bw run
          that reached a solver logged bv-solver=prop; no smt-bw run timed
          out (each check ends at the budget); at least one harness reaches
          the error. (The last three added after the fresh review: without
          them, local search finding nothing, or never ending, could pass.)

Then negative controls: doctored copies of the data, each of which must add
a problem. Prints "LOCALSEARCH <part>: ..." lines, then LOCALSEARCH PASS or
LOCALSEARCH FAIL (exit 1).
"""
import ast, collections, os, re, shutil, sys, tempfile

DIR = sys.argv[1]
QUICK = os.environ.get('QUICK') == '1'
FINE = {'SAME', 'BW-UNKNOWN', 'NO-ANSWER'}
BUDGET = {'prop-nprops=10000', 'prop-nupdates=2000000'}
UNLIMITED = {'prop-nprops=0', 'prop-nupdates=0'}
PROP = {'produce-models=1', 'bv-solver=prop'}


def read(path):
    try:
        with open(path, errors='replace') as f:
            return f.read()
    except OSError:
        return None


def answer(text):
    """the last sat/unsat/unknown line, and the exit status"""
    ans = re.findall(r'^(sat|unsat|unknown)$', text or '', re.M)
    rc = re.findall(r'^rc (\d+)$', text or '', re.M)
    return (ans[-1] if ans else 'none'), (int(rc[-1]) if rc else None)


def options_lines(text):
    """the option sets of the --log=bw.opts lines, in order"""
    return [set(m.group(1).split())
            for m in re.finditer(r'^Bitwuzla options: ?(.*)$', text or '', re.M)]


def lit_summary(d, tag):
    """(commands, with the solver flag, lit's summary) of DIR/lit.log"""
    m = re.search(r'^' + re.escape(tag) + r' \| seahorn/sea commands: (\d+), '
                  r'with solver flag: (\d+) \| (.*)$', read(os.path.join(d, 'lit.log')) or '',
                  re.M)
    if not m:
        return None
    return int(m.group(1)), int(m.group(2)), re.sub(r'\s+', ' ', m.group(3)).strip()


def answers(path):
    """{TEST#k: answer} of a rerun_lit_tests.py output"""
    out = {}
    for m in re.finditer(r"^\S+\s+rc=\S+ ans=\[(.*?)\] expect=\[.*?\] (\S+) ::",
                         read(path) or '', re.M):
        a = re.findall(r"'(sat|unsat|unknown)'", m.group(1))
        out[m.group(2)] = a[-1] if a else 'none'
    return out


def lit_status(path):
    """{test file: lit status} of a lit -a log"""
    return {m.group(2): m.group(1) for m in re.finditer(
        r'^(PASS|FAIL|XFAIL|XPASS|UNSUPPORTED): \S+ :: (\S+)', read(path) or '', re.M)}


def default_dir(d):
    p = (read(os.path.join(d, 'default-dir')) or '').strip()
    return p if p else os.path.join(d, 'default')


def check_lit(d, problems, info):
    dd = default_dir(d)
    for suite in ('opsem', 'opsem2'):
        base = lit_summary(dd, f'{suite}-smt-bw')
        z3 = answers(os.path.join(dd, f'answers-{suite}-smt-z3.txt'))
        bw = answers(os.path.join(dd, f'answers-{suite}-smt-bw.txt'))
        if base is None or not z3 or not bw:
            problems.append(f'default: no lit summary or answers for {suite}')
            continue
        for c in ('P', 'Q'):
            cd = os.path.join(d, c)
            opts = (read(os.path.join(cd, 'options')) or '').split()
            if not opts:
                problems.append(f'{c}: no options recorded')
                continue
            got = lit_summary(cd, f'{suite}-smt-bw')
            if got is None:
                problems.append(f'{c} {suite}: no lit summary')
                continue
            # -- lit stops a test at its first failing RUN line, so under P
            # -- (where tests fail on unknown) fewer commands run; the rerun
            # -- covers every RUN line (checked below)
            if (c == 'Q' and got[1] != base[1]) or got[1] == 0:
                problems.append(f'{c} {suite}: {got[1]} solving commands, default {base[1]}')
            cmds = [l for l in (read(os.path.join(cd, f'{suite}-smt-bw.log')) or '').splitlines()
                    if l.startswith('# executed command:')
                    and re.search(r'/(seahorn|sea) ', l) and '--horn-bmc-solver=smt-bw' in l]
            missing = [l for l in cmds if not all(o in l.split() for o in opts)]
            if not cmds or missing:
                problems.append(f'{c} {suite}: {len(missing)} of {len(cmds)} solving '
                                'commands lack an option')
            text = read(os.path.join(cd, f'compare-{suite}.txt')) or ''
            m = re.search(r'^all RUN lines: (\{.*\})$', text, re.M)
            counts = ast.literal_eval(m.group(1)) if m else None
            if not counts:
                problems.append(f'{c} {suite}: no comparison')
                continue
            bad = {k: v for k, v in counts.items() if k not in FINE}
            if bad:
                problems.append(f'{c} {suite}: {bad} '
                                + '; '.join(re.findall(r'^(?:DIFFERENT|Z3-UNKNOWN).*$', text, re.M)[:3]))
            mine = answers(os.path.join(cd, f'answers-{suite}-smt-bw.txt'))
            if sum(counts.values()) != len(z3) or set(mine) != set(z3):
                problems.append(f'{c} {suite}: {sum(counts.values())} RUN lines compared, '
                                f'{len(mine)} rerun, smt-z3 has {len(z3)}')
            if c == 'Q':
                if got[2] != base[2]:
                    problems.append(f'Q {suite}: lit results {got[2]!r}, default {base[2]!r}')
                diff = sorted(k for k in set(bw) | set(mine) if bw.get(k) != mine.get(k))
                if diff:
                    problems.append(f'Q {suite}: answers differ from the default smt-bw '
                                    f'run in {diff[:5]}')
                info.append(f'Q {suite} RUN lines {dict(sorted(counts.items()))}; '
                            f'lit {got[2]}')
            else:
                pairs = collections.Counter((z3.get(k), mine.get(k)) for k in mine)
                # -- the default smt-bw run is unknown on a few unsat lines too
                # -- (constant arrays), so only lines it decides count
                # -- (stricter than first written: a control showed the
                # -- default's own unknowns passed the first version)
                ran = sum(1 for k, a in mine.items()
                          if a == 'unknown' and z3.get(k) == 'unsat' and bw.get(k) == 'unsat')
                if ran == 0:
                    problems.append(f'P {suite}: no line the default decides unsat is '
                                    'unknown (local search did not run)')
                status = lit_status(os.path.join(cd, f'{suite}-smt-bw.log'))
                passed = sorted(k for k, a in mine.items() if a == 'unknown'
                                and status.get(k.split('#')[0]) not in ('FAIL', 'XFAIL'))
                if passed:
                    problems.append(f'P {suite}: unknown in a test lit did not fail: '
                                    f'{passed[:5]}')
                info.append(f'P {suite} RUN lines {dict(sorted(counts.items()))}; '
                            f'Z3 sat: {pairs[("sat", "sat")]} sat, '
                            f'{pairs[("sat", "unknown")]} unknown; '
                            f'Z3 unsat: {pairs[("unsat", "unsat")]} unsat, '
                            f'{pairs[("unsat", "unknown")]} unknown; lit {got[2]}')


def report_lines(text):
    """opsem's report lines, without colours and the instruction"""
    text = re.sub(r'\x1b\[[0-9;]*m', '', text or '')
    return re.findall(r'^(?:Info|Error): ((?:vacuity|assertion) (?:passed|failed) '
                      r'\((?:sat|unsat|unknown)\))', text, re.M)


def solve_time(text):
    m = re.search(r'^BRUNCH_STAT BMC\.solve ([0-9.]+)$', text or '', re.M)
    return float(m.group(1)) if m else -1.0


def check_hand(d, problems, info):
    before = len(problems)
    h = os.path.join(d, 'hand')
    log = lambda n: read(os.path.join(h, n + '.log'))
    checks = 0

    def want(cond, what):
        nonlocal checks
        checks += 1
        if not cond:
            problems.append('hand ' + what)

    want(answer(log('safe-default')) == ('unsat', 0),
         f'safe-default: {answer(log("safe-default"))}, expected unsat')
    want(answer(log('safe-P')) == ('unknown', 0),
         f'safe-P: {answer(log("safe-P"))}, expected unknown, exit 0')
    want(not os.path.exists(os.path.join(h, 'safe-P.harness.ll')),
         'safe-P: a --cex harness was written after unknown')
    want(options_lines(log('safe-P')) == [PROP | BUDGET],
         f'safe-P: options logged {options_lines(log("safe-P"))}, expected the budget')
    # -- the vacuity checks: under P, nothing passes that the default does
    # -- not pass, and something is unknown
    base, mine = report_lines(log('vac-default')), report_lines(log('vac-P'))
    want('assertion passed (unsat)' in base,
         f'vac-default: report lines {base}, expected an assertion passed (unsat)')
    new = [l for l in mine if l not in base and not l.endswith('failed (unknown)')]
    want(not new and any(l.endswith('failed (unknown)') for l in mine),
         f'vac-P: report lines {mine} against the default {base}')
    want(answer(log('vac-P')) == ('unknown', 0), f'vac-P: {answer(log("vac-P"))}')
    want(options_lines(log('vac-P')) == [PROP | BUDGET] * 2,
         f'vac-P: options logged {options_lines(log("vac-P"))}, expected the budget twice')
    # -- a time limit: the budget stays; with both limits 0, local search
    # -- runs to the time limit
    for name, logged, lo, hi in (('time-P', [PROP | BUDGET], 0.0, 4.0),
                                 ('time-P0', [PROP | UNLIMITED], 4.8, 6.0)):
        t = log(name)
        secs = solve_time(t)
        want(answer(t) == ('unknown', 0) and lo <= secs <= hi,
             f'{name}: {answer(t)} after {secs} s of solving, expected unknown '
             f'after {lo} to {hi} s')
        want(options_lines(t) == logged,
             f'{name}: options logged {options_lines(t)}, expected {logged}')
        want('no step limit' not in (t or ''), f'{name}: the no-limit warning')
    t = log('bug-P')
    want(answer(t) == ('sat', 0) and os.path.exists(os.path.join(h, 'bug-P.harness.ll')),
         f'bug-P: {answer(t)}, expected sat with a harness')
    info.append(f'hand: {checks - (len(problems) - before)} of {checks} checks as expected; '
                f'time-P solving {solve_time(log("time-P"))} s, '
                f'time-P0 {solve_time(log("time-P0"))} s')


def runs_logged_prop(paths, problems, what):
    """every log in paths logged bv-solver=prop"""
    bad = [os.path.basename(p) for p in paths
           if not any('bv-solver=prop' in s for s in options_lines(read(p)))]
    if not paths or bad:
        problems.append(f'{what}: {len(bad)} of {len(paths)} smt-bw runs did not log '
                        f'bv-solver=prop {bad[:3]}')


def check_traces(d, problems, info):
    text = read(os.path.join(d, 'traces.log')) or ''
    m = re.search(r'^TRACES: .*$', text, re.M)
    rc = answer(text)[1]
    if not m or rc != 0:
        problems.append(f'traces: rc {rc}, {m.group(0) if m else "no summary"}')
    rows = re.findall(r'^(\S+)\s+smt-bw\s+(\S+)\s.*?\s(OK|KNOWN \(no values\)|PENDING|UNKNOWN|FAIL.*)$',
                      text, re.M)
    bad = [r for r in rows if r[2].startswith('FAIL')]
    if not rows or bad:
        problems.append(f'traces: smt-bw rows {len(rows)}, failing {bad[:3]}')
    sat = sum(r[1] == 'sat' for r in rows)
    if sat == 0:
        problems.append('traces: no smt-bw row is sat (local search found nothing)')
    runs_logged_prop(sorted(os.path.join(d, 'traces', f) for f in os.listdir(os.path.join(d, 'traces'))
                            if f.endswith('.smt-bw.log'))
                     if os.path.isdir(os.path.join(d, 'traces')) else [], problems, 'traces')
    info.append(f'traces: {m.group(0) if m else "none"}; smt-bw sat {sat} of {len(rows)}')


def check_random(d, problems, info):
    text = read(os.path.join(d, 'random.log')) or ''
    rc = answer(text)[1]
    if rc != 0 or 'RANDOM PROGRAMS PASS' not in text:
        problems.append(f'random: rc {rc}, no RANDOM PROGRAMS PASS')
    runs = os.path.join(d, 'random', 'runs')
    # -- a program the front end discharged builds no solver, so logs nothing
    discharged = {l.split('\t')[0] for l in (read(os.path.join(d, 'random', 'results.tsv'))
                                             or '').splitlines()[1:]
                  if l.split('\t')[7:8] == ['smt-bw'] and l.split('\t')[9:10] == ['FRONTEND-OK']}
    runs_logged_prop(sorted(os.path.join(runs, f) for f in os.listdir(runs)
                            if f.endswith('.smt-bw.log')
                            and f.split('.')[0] not in discharged) if os.path.isdir(runs) else [],
                     problems, 'random')
    counts = dict(re.findall(r'^\s*(smt-bw [A-Z-]+(?: [a-z]+)*): (\d+)$', text, re.M))
    rows = [l.split('\t') for l in (read(os.path.join(d, 'random', 'results.tsv'))
                                    or '').splitlines()[1:]]
    timeouts = [r[0] for r in rows if r[7:9] == ['smt-bw', 'timeout']]
    if timeouts:
        problems.append(f'random: {len(timeouts)} smt-bw runs timed out {timeouts[:3]}')
    reached = re.search(r'^smt-bw harness reached: (\d+)$', text, re.M)
    if not reached or int(reached.group(1)) == 0:
        problems.append('random: no smt-bw harness reaches the error '
                        '(local search found nothing)')
    info.append(f'random: {counts}')


def judge(d, quick):
    problems, info = [], []
    if not quick:
        check_lit(d, problems, info)
    check_hand(d, problems, info)
    if not quick:
        check_traces(d, problems, info)
        check_random(d, problems, info)
    return problems, info


def doctored(d, rel, old, new, count=1):
    """a copy of d with old replaced by new in rel (count times; 0: all).
    old may instead be a function from the text to the doctored text, or
    None to create rel with new as its text"""
    tmp = tempfile.mkdtemp(prefix='localsearch-control-')
    dst = os.path.join(tmp, 'd')
    shutil.copytree(d, dst, ignore=shutil.ignore_patterns('*.xml', 'opsem2-patched', 'progs',
                                                          'native'))
    p = os.path.join(dst, rel)
    text = read(p)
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


def drop_from_executed(option):
    """the text with option removed from the first command lit executed
    that has it"""
    def f(text):
        lines = text.split('\n')
        for i, l in enumerate(lines):
            if l.startswith('# executed command:') and option in l.split():
                lines[i] = ' '.join(w for w in l.split(' ') if w != option)
                return '\n'.join(lines)
        return None
    return f


def answers_of_default(d):
    """P's opsem answers replaced by the default smt-bw run's (as if local
    search had not run)"""
    def f(text):
        return read(os.path.join(default_dir(d), 'answers-opsem-smt-bw.txt'))
    return f


def fast_solve(text):
    """the text with the solving time made 0.1 s"""
    return re.sub(r'BRUNCH_STAT BMC\.solve [0-9.]+', 'BRUNCH_STAT BMC.solve 0.1', text)


def no_harness(text):
    """the random programs' summary with no harness reaching the error"""
    return re.sub(r'^smt-bw harness reached: \d+$', 'smt-bw harness reached: 0',
                  text, flags=re.M)


def slow_solve(text):
    """the text with the solving time made 5.1 s"""
    return re.sub(r'BRUNCH_STAT BMC\.solve [0-9.]+', 'BRUNCH_STAT BMC.solve 5.1', text)


def main():
    problems, info = judge(DIR, QUICK)
    for line in info:
        print('LOCALSEARCH ' + line)
    for p in problems:
        print('PROBLEM ' + p)

    controls = []
    if not QUICK:
        first_fail = re.search(r'^FAIL: \S+ :: (\S+) ',
                               read(os.path.join(DIR, 'P', 'opsem-smt-bw.log')) or '', re.M)
        controls += [
            ('a DIFFERENT answer under P', 'P/compare-opsem.txt', "'SAME': ",
             "'DIFFERENT': 1, 'SAME': ", 1),
            ('a RUN line not compared under Q', 'Q/compare-opsem2.txt', "{'SAME': ",
             "{'MISSING': 1, 'SAME': "),
            ('a command without the option', 'P/opsem-smt-bw.log',
             drop_from_executed('--horn-bw-opt=bv-solver=prop'), None),
            ('other lit results under Q', 'Q/lit.log', 'Passed: 50', 'Passed: 49'),
            ('an answer under Q not the default', 'Q/answers-opsem-smt-bw.txt',
             "ans=['unsat']", "ans=['unknown']", 1),
            ('local search did not run', 'P/answers-opsem-smt-bw.txt',
             answers_of_default(DIR), None),
            ('an unknown in a passing test', 'P/opsem-smt-bw.log',
             f'FAIL: Seahorn :: {first_fail.group(1)} ' if first_fail else 'no such line',
             f'PASS: Seahorn :: {first_fail.group(1)} ' if first_fail else ''),
            ('a failing counterexample', 'traces.log', 'TRACES: ',
             'x      smt-bw  sat          3      2 no            FAIL: harness does not reach the error\nTRACES: '),
            ('a smt-bw trace run without the option', 'traces/inc.smt-bw.log',
             'bv-solver=prop', 'bv-solver=bitblast', 0),
            ('a random program timed out', 'random/results.tsv',
             '\tsmt-bw\tunknown\t', '\tsmt-bw\ttimeout\t', 1),
            ('no random harness reaches the error', 'random.log', no_harness, None),
            ('random programs failed', 'random.log', 'RANDOM PROGRAMS PASS',
             'RANDOM PROGRAMS FAIL'),
        ]
    controls += [
        ('the safe program answered unsat under P', 'hand/safe-P.log', '\nunknown\n', '\nunsat\n'),
        ('a harness after unknown', 'hand/safe-P.harness.ll', None, '; harness\n'),
        ('an assertion passed under P', 'hand/vac-P.log', 'assertion failed (unknown)',
         'assertion passed (unsat)'),
        ('the budget not logged', 'hand/safe-P.log', ' prop-nprops=10000', ''),
        ('the budget lifted by a time limit', 'hand/time-P.log', 'prop-nprops=10000',
         'prop-nprops=0'),
        ('the search ran to the time limit with the budget', 'hand/time-P.log',
         slow_solve, None),
        ('the unlimited search stopped before the time limit', 'hand/time-P0.log',
         fast_solve, None),
        ('the bug not found', 'hand/bug-P.log', '\nsat\n', '\nunknown\n'),
    ]
    base = set(problems)
    caught = 0
    for c in controls:
        name, rel, old, new = c[:4]
        made = doctored(DIR, rel, old, new, c[4] if len(c) > 4 else 0)
        if made is None:
            print(f'LOCALSEARCH control {name}: could not be made in {rel}: FAILED')
            continue
        tmp, dst = made
        p, _ = judge(dst, QUICK)
        shutil.rmtree(tmp)
        if set(p) - base:
            caught += 1
            print(f'LOCALSEARCH control {name}: FAILED (good)')
        else:
            print(f'LOCALSEARCH control {name}: passed (BAD)')
    print(f'LOCALSEARCH controls: {caught}/{len(controls)} failed as they should')
    ok = not problems and caught == len(controls)
    print('LOCALSEARCH PASS' if ok else 'LOCALSEARCH FAIL')
    sys.exit(0 if ok else 1)


main()
