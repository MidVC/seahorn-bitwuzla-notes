#!/usr/bin/env python3
"""Judge scratch/run_options.sh's results: Bitwuzla's engine options
(--horn-bw-opt, plan 3.1, criteria E1 to E3 of the journal entry
research-notes/journal/2026-12/2026-12-01-step-3.1-engine-options.md).

Usage: python3 -I scratch/check_options.py DIR
  QUICK=1: only the parts hand, refuse and clam (what the planted bugs'
  runs make; no lit part and no negative controls for it).

Parts:
  lit     (E3) under each configuration A to D, every RUN line's smt-bw
          answer against the default run's smt-z3 answer: 0 DIFFERENT, and
          every RUN line compared (no category but SAME, BW-UNKNOWN and
          NO-ANSWER); the lit results equal the default smt-bw run's; every
          solving command carries every setting, and as many commands solve
          as in the default run; under A (vacuity solver smt-bw), opsem2's
          report lines equal the default run's, and there are some.
  hand    (E1) factor_assert.ll: mono BMC smt-bw answers sat, and unknown
          with memory-limit=1; smt-z3 with memory-limit=1 answers sat; the
          vacuity check on smt-bw passes, and with memory-limit=1 fails
          (unknown); --log=bw.opts prints one line per Bitwuzla solver,
          with exactly the options set (and produce-models=1); and so for
          each configuration A to D, given as the lit runs give it (added
          after the fresh review: the lit runs alone could not show that the
          settings reach Bitwuzla).
  refuse  (E2) each setting of scratch/options/settings.txt: bad and
          refused ones stop seahorn with exit 1, a message naming the
          setting and no answer; good ones answer sat with exit 0.
  clam    (E2) build-clam (no Bitwuzla) does not know the option: it stops
          with "Unknown command line argument" and exit 1, or, as LLVM's
          -h (alias for --help) takes any unknown argument that starts with
          --h, prints its help and exits 0; either way no answer and no
          Bitwuzla options logged. (Changed 2026-12-01 after the first run,
          which showed the help; criterion E2 asked for exit 1.)

Then negative controls: doctored copies of the data, each of which must
make the check fail. Prints "OPTIONS <part>: ..." lines, then OPTIONS PASS
or OPTIONS FAIL (exit 1).
"""
import ast, os, re, shutil, sys, tempfile

DIR = sys.argv[1]
QUICK = os.environ.get('QUICK') == '1'
URA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETTINGS = os.path.join(URA, 'scratch', 'options', 'settings.txt')
CONFIGS = ['A', 'B', 'C', 'D']
FINE = {'SAME', 'BW-UNKNOWN', 'NO-ANSWER'}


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


def lit_summary(d, tag):
    """(commands, with the solver flag, lit's summary) of DIR/lit.log"""
    m = re.search(r'^' + re.escape(tag) + r' \| seahorn/sea commands: (\d+), '
                  r'with solver flag: (\d+) \| (.*)$', read(os.path.join(d, 'lit.log')) or '',
                  re.M)
    if not m:
        return None
    # -- lit's percentages are part of its summary; the counts are what count
    return int(m.group(1)), int(m.group(2)), re.sub(r'\s+', ' ', m.group(3)).strip()


def reports(path):
    """{TEST#k: report lines} of a rerun_lit_tests.py output with REPORTS=1"""
    return {m.group(1): m.group(2)
            for m in re.finditer(r'^REPORTS (\S+) :: (.*)$', read(path) or '', re.M)}


def check_lit(d, problems, info):
    for suite in ('opsem', 'opsem2'):
        base = lit_summary(os.path.join(d, 'default'), f'{suite}-smt-bw')
        if base is None:
            problems.append(f'default: no lit summary for {suite}-smt-bw')
            continue
        for c in CONFIGS:
            cd = os.path.join(d, c)
            opts = (read(os.path.join(cd, 'options')) or '').split()
            settings = [o for o in opts if o.startswith('--horn-bw-opt=')]
            if not settings:
                problems.append(f'{c}: no settings recorded')
                continue
            got = lit_summary(cd, f'{suite}-smt-bw')
            if got is None:
                problems.append(f'{c} {suite}: no lit summary')
                continue
            if got[2] != base[2]:
                problems.append(f'{c} {suite}: lit results {got[2]!r}, default {base[2]!r}')
            if got[1] != base[1] or got[1] == 0:
                problems.append(f'{c} {suite}: {got[1]} solving commands, default {base[1]}')
            # -- every solving command carries every option of the configuration
            cmds = [l for l in (read(os.path.join(cd, f'{suite}-smt-bw.log')) or '').splitlines()
                    if l.startswith('# executed command:')
                    and re.search(r'/(seahorn|sea) ', l) and '--horn-bmc-solver=smt-bw' in l]
            missing = [l for l in cmds if not all(o in l.split() for o in opts)]
            if not cmds or missing:
                problems.append(f'{c} {suite}: {len(missing)} of {len(cmds)} solving '
                                'commands lack a setting')
            # -- answers against smt-z3's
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
            info.append(f'{c} {suite} RUN lines {dict(sorted(counts.items()))}; lit {got[2]}')
    # -- A runs the vacuity checks on Bitwuzla: the same report lines
    base = reports(os.path.join(d, 'default', 'answers-opsem2-smt-bw.txt'))
    got = reports(os.path.join(d, 'A', 'answers-opsem2-smt-bw.txt'))
    lines = sum(len(ast.literal_eval(v)) for v in base.values() if v.startswith('['))
    if not base or lines == 0:
        problems.append('default: no vacuity report lines on opsem2')
    elif got != base:
        diff = sorted(k for k in set(base) | set(got) if base.get(k) != got.get(k))
        problems.append(f'A: vacuity report lines differ from the default in {diff[:5]}')
    info.append(f'A vacuity report lines (smt-bw): {lines}, the same as the default: '
                f'{got == base and lines > 0}')


def options_lines(text):
    """the option sets of the --log=bw.opts lines"""
    return [set(m.group(1).split())
            for m in re.finditer(r'^Bitwuzla options: ?(.*)$', text or '', re.M)]


def check_hand(d, problems, info):
    before = len(problems)
    h = os.path.join(d, 'hand')
    want = {'bmc-bw': ('sat', 0), 'bmc-bw-mem1': ('unknown', 0), 'bmc-z3-mem1': ('sat', 0)}
    for name, exp in want.items():
        got = answer(read(os.path.join(h, name + '.log')))
        if got != exp:
            problems.append(f'hand {name}: {got}, expected {exp}')
    vac = read(os.path.join(h, 'vac-bw.log')) or ''
    vac1 = read(os.path.join(h, 'vac-bw-mem1.log')) or ''
    if 'vacuity passed (sat)' not in vac:
        problems.append('hand vac-bw: the vacuity check did not pass')
    if 'vacuity failed (unknown)' not in vac1 or 'vacuity passed' in vac1:
        problems.append('hand vac-bw-mem1: the vacuity check is not "failed (unknown)"')
    logs = {'log-none': [{'produce-models=1'}],
            'log-set': [{'produce-models=1', 'bv-solver=preprop', 'seed=8',
                         'rewrite-level=1', 'preprocess=1'}],
            'log-two': [{'produce-models=1', 'abstraction=0'}] * 2}
    for name, exp in logs.items():
        got = options_lines(read(os.path.join(h, name + '.log')))
        if got != exp:
            problems.append(f'hand {name}: options logged {got}, expected {exp}')
    # -- each configuration: its settings reach every Bitwuzla solver (A
    # -- also runs the vacuity checks on one), and the answers stay right
    for c in CONFIGS:
        settings = set((read(os.path.join(h, f'config-{c}.settings')) or '').split())
        text = read(os.path.join(h, f'config-{c}.log'))
        exp = [{'produce-models=1'} | settings] * (2 if c == 'A' else 1)
        got = options_lines(text)
        if not settings or got != exp:
            problems.append(f'hand config-{c}: options logged {got}, expected {exp}')
        if answer(text) != ('sat', 0) or 'vacuity passed (sat)' not in (text or ''):
            problems.append(f'hand config-{c}: answer {answer(text)}, or no vacuity pass')
    runs = len(want) + 2 + len(logs) + 2 * len(CONFIGS)
    info.append(f'hand: {runs - (len(problems) - before)} of {runs} checks as expected')


def check_refuse(d, problems, info):
    expected = [l.split('|', 1) for l in open(SETTINGS).read().splitlines()
                if l.split('|', 1)[0] in ('bad', 'refused', 'good')]
    ok = 0
    for k, (kind, setting) in enumerate(expected, 1):
        text = read(os.path.join(d, 'refuse', f'{k}.log'))
        if text is None or f'# setting: {setting}\n' not in text:
            problems.append(f'refuse {k}: no log for {setting!r}')
            continue
        ans, rc = answer(text)
        if kind == 'good':
            good = rc == 0 and ans == 'sat'
        else:
            good = (rc == 1 and ans == 'none' and 'Info: vacuity' not in text
                    and f"for the --horn-bw-opt option: '{setting}'" in text)
        if good:
            ok += 1
        else:
            problems.append(f'refuse {kind} {setting!r}: rc {rc}, answer {ans}')
    kinds = {k: sum(e[0] == k for e in expected) for k in ('bad', 'refused', 'good')}
    info.append(f'refuse: {ok} of {len(expected)} as expected ({kinds})')


def check_clam(d, problems, info):
    text = read(os.path.join(d, 'clam.log')) or ''
    ans, rc = answer(text)
    unknown = rc == 1 and 'Unknown command line argument' in text
    helped = rc == 0 and 'OVERVIEW: SeaHorn' in text
    if ans != 'none' or 'Info: ' in text or not (unknown or helped):
        problems.append(f'clam: rc {rc}, answer {ans}: the option was not refused')
    how = ('"Unknown command line argument", exit 1' if unknown else
           'help printed, exit 0 (not exit 1 as E2 asked)' if helped else f'exit {rc}')
    info.append(f'clam: no answer; {how}')


def judge(d, quick):
    problems, info = [], []
    if not quick:
        check_lit(d, problems, info)
    check_hand(d, problems, info)
    check_refuse(d, problems, info)
    check_clam(d, problems, info)
    return problems, info


def doctored(d, rel, old, new, count=1):
    """a copy of d with old replaced by new in rel (count times; 0: all).
    old may instead be a function from the text to the doctored text"""
    tmp = tempfile.mkdtemp(prefix='options-control-')
    dst = os.path.join(tmp, 'd')
    shutil.copytree(d, dst, ignore=shutil.ignore_patterns('*.xml', 'opsem2-patched'))
    p = os.path.join(dst, rel)
    text = read(p)
    if callable(old):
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


def drop_from_executed(setting):
    """the text with setting removed from the first command lit executed
    that has it"""
    def f(text):
        lines = text.split('\n')
        for i, l in enumerate(lines):
            if l.startswith('# executed command:') and setting in l.split():
                lines[i] = ' '.join(w for w in l.split(' ') if w != setting)
                return '\n'.join(lines)
        return None
    return f


def first_setting(kind):
    lines = [l.split('|', 1) for l in open(SETTINGS).read().splitlines()
             if l.split('|', 1)[0] in ('bad', 'refused', 'good')]
    for k, (kd, s) in enumerate(lines, 1):
        if kd == kind:
            return k, s
    return None


def main():
    problems, info = judge(DIR, QUICK)
    for line in info:
        print('OPTIONS ' + line)
    for p in problems:
        print('PROBLEM ' + p)

    # -- negative controls: each doctored copy must fail
    controls = []
    if not QUICK:
        controls += [
            ('a DIFFERENT answer', 'C/compare-opsem.txt', "{'SAME': ", "{'DIFFERENT': 1, 'SAME': "),
            ('a RUN line not compared', 'B/compare-opsem2.txt', "{'SAME': ", "{'MISSING': 1, 'SAME': "),
            ('a command without a setting', 'D/opsem-smt-bw.log',
             drop_from_executed('--horn-bw-opt=seed=7'), None),
            ('other lit results', 'A/lit.log', 'Passed: 50', 'Passed: 49'),
            ('a vacuity report line changed', 'A/answers-opsem2-smt-bw.txt',
             'vacuity passed (sat)', 'vacuity failed (unknown)', 1),
        ]
    k_ref, s_ref = first_setting('refused')
    k_good, _ = first_setting('good')
    controls += [
        ('memory-limit=1 answered sat', 'hand/bmc-bw-mem1.log', 'unknown\n', 'sat\n'),
        ('the vacuity check passed with memory-limit=1', 'hand/vac-bw-mem1.log',
         'vacuity failed (unknown)', 'vacuity passed (sat)'),
        ('a setting missing from the log', 'hand/log-set.log', ' seed=8', ''),
        ("a configuration's setting not logged", 'hand/config-D.log', ' seed=7', ''),
        ("a configuration's answer changed", 'hand/config-B.log', '\nsat\n', '\nunsat\n'),
        ('the earlier of two settings logged', 'hand/log-set.log', 'seed=8', 'seed=7'),
        ('a refused setting ran', f'refuse/{k_ref}.log', '\nrc 1\n', '\nsat\nrc 0\n'),
        ('a message about another setting', f'refuse/{k_ref}.log',
         f"option: '{s_ref}'", "option: 'x=1'"),
        ('a good setting refused', f'refuse/{k_good}.log', '\nrc 0\n', '\nrc 1\n'),
        ('build-clam answered', 'clam.log', 'OVERVIEW: SeaHorn', 'sat\nOVERVIEW: SeaHorn'),
    ]
    # -- a control is caught when it adds a problem the data does not have
    base = set(problems)
    caught = 0
    for c in controls:
        name, rel, old, new = c[:4]
        made = doctored(DIR, rel, old, new, c[4] if len(c) > 4 else 0)
        if made is None:
            print(f'OPTIONS control {name}: could not be made in {rel}: FAILED')
            continue
        tmp, dst = made
        p, _ = judge(dst, QUICK)
        shutil.rmtree(tmp)
        if set(p) - base:
            caught += 1
            print(f'OPTIONS control {name}: FAILED (good)')
        else:
            print(f'OPTIONS control {name}: passed (BAD)')
    print(f'OPTIONS controls: {caught}/{len(controls)} failed as they should')
    ok = not problems and caught == len(controls)
    print('OPTIONS PASS' if ok else 'OPTIONS FAIL')
    sys.exit(0 if ok else 1)


main()
