#!/usr/bin/env python3
"""Judge scratch/run_cores.sh's results: cores of assertions (plan 3.3,
criteria C3 to C6 of the journal entry
research-notes/journal/2026-12/2026-12-16-step-3.3-assertion-cores.md).

Usage: python3 -I scratch/check_cores.py DIR
  QUICK=1: only the part hand (what the planted bugs' runs make; no lit
  part, and no negative controls for it).

Parts:
  lit   (C5, C6) opsem and opsem2 with smt-bw and --log=bmc_core, every RUN
        line rerun with --horn-bmc-check-core:
        - every answer equals the default smt-bw run's, on the same RUN
          lines; the lit results equal the default run's; every smt-bw
          command lit executed has --log=bmc_core;
        - every RUN line exits as in the default run; as many lines could
          not be expanded (CANNOT-EXPAND, SUBST-MISMATCH) as there;
        - (a core's constraints are counted, not its lines: Expr's printer
          writes an n-ary operator over several lines)
        - every RUN line answering unsat has a check file of one line,
          CORE-UNSAT or NO-CORE (CORE-UNKNOWN is counted and its RUN lines
          listed; CORE-SAT is a problem); its output has a CORE block of K
          lines for CORE-UNSAT K of N (K < N or K = N), and none, with the
          warning, for NO-CORE; no other RUN line has a check file or a CORE
          block;
        - NO-CORE only because a check with a time limit answered unknown
          (with cores on, or of the core alone): any other reason is a
          problem, and so is any of the adapter's or engine's errors about
          cores (every assertion given as the core, a check that contradicts
          the first, a core sat on its own);
        - CORE-UNSAT on at least 90% of the unsat RUN lines;
        - reported, not judged: core sizes against the formula and against
          the direct Z3 engine's (minimal) cores on the same RUN lines, the
          NO-CORE reasons, and the time to get the cores. At least one Z3
          engine core must be found (or nothing was compared).
  hand  (C3, C4) opsem's memset.symbolic.unaligned.unsat.ll: smt-bw (RUN 1)
        and the direct z3 engine (RUN 2) unsat with a core that has a
        "(not printed: ...)" line and no line over 1 MB; smt-bw's check
        CORE-UNSAT; the direct engine on RUN 1, killed after 60 s in its
        core (exit 124), unsat on its output. cores_slow.c with
        --horn-bmc-solver-timeout=2: NO-CORE after 2 to 3 s; cores.c with a
        check file holding a line: that line, then CORE-UNSAT; calloc.02.ll
        RUN 1: unknown, no CORE block, no check file. No hand run's output
        has an error about cores. scratch/mwe/cores_slow.c: with --horn-bmc-core-timeout=2,
        unsat, no CORE block, NO-CORE after 2 to 3 s ("with cores on, the
        check answered unknown"); with no limit, killed after 10 s (exit
        124), unsat on its output and no check file. scratch/mwe/cores.c: smt-bw unsat with a CORE block and
        CORE-UNSAT K of N, K < N; smt-z3 unsat, no CORE block, the warning
        and NO-CORE "this solver gives no cores of assertions"; the direct
        z3 engine unsat with a CORE block and no check file; without
        --log=bmc_core, unsat, no CORE block, no check file. inc.c (sat):
        no CORE block, no check file. inc_safe.c: CORE-UNSAT. Under local
        search alone (cores.c, inc_safe.c): unsat (the first check's
        answer), no CORE block, the warning and NO-CORE "with cores on, the
        check answered unknown". Every run exits 0.

Then negative controls: doctored copies of the data, each of which must add
a problem. Prints "CORES <part>: ..." lines, then CORES PASS or CORES FAIL
(exit 1).
"""
import collections, os, re, shutil, sys, tempfile

DIR = sys.argv[1]
QUICK = os.environ.get('QUICK') == '1'
CHECK_LINE = re.compile(r'^(CORE-UNSAT|CORE-SAT|CORE-UNKNOWN) (\d+) of (\d+) (\d+) ms$')
NO_CORE_LINE = re.compile(r'^NO-CORE (\d+) ms (.+)$')
CORE_BLOCK = re.compile(r'^CORE BEGIN\n(.*?)^CORE END$', re.M | re.S)


def read(path):
    try:
        with open(path, errors='replace') as f:
            return f.read()
    except OSError:
        return None


def answers(path):
    """{TEST#k: answer} of a rerun_lit_tests.py output"""
    return {k: a for k, (a, _) in answers_rc(path).items()}


def answers_rc(path):
    """{TEST#k: (answer, exit code)} of a rerun_lit_tests.py output"""
    out = {}
    for m in re.finditer(r"^\S+\s+rc=(\S+) ans=\[(.*?)\] expect=\[.*?\] (\S+) ::",
                         read(path) or '', re.M):
        a = re.findall(r"'(sat|unsat|unknown)'", m.group(2))
        out[m.group(3)] = (a[-1] if a else 'none', m.group(1))
    return out


def unexpanded(path):
    """the lines of a rerun_lit_tests.py output about RUN lines it could not
    expand"""
    return len(re.findall(r'^(CANNOT-EXPAND|SUBST-MISMATCH) ', read(path) or '', re.M))


# -- the only reasons for no core in the lit run: a limit ran out
NO_CORE_OK = ('with cores on, the check answered unknown',
              'the core alone answered unknown')
# -- errors of the adapter and the engine about cores
CORE_ERRORS = re.compile(r'the core is every assertion|one of the two answers is wrong|'
                         r'unsat core is sat on its own')


def lit_summary(d, tag):
    """lit's summary in DIR/lit.log for TAG, without the time"""
    m = re.search(r'^' + re.escape(tag) + r' \| seahorn/sea commands: (\d+), '
                  r'with solver flag: (\d+) \| (.*)$', read(os.path.join(d, 'lit.log')) or '',
                  re.M)
    if not m:
        return None
    return re.sub(r'\s+', ' ', m.group(3)).strip()


def default_dir(d):
    p = (read(os.path.join(d, 'default-dir')) or '').strip()
    return p if p else os.path.join(d, 'default')


def cores_in(text):
    """the CORE blocks of an output, each a list of its constraints. Expr's
    printer writes an n-ary operator over several lines ("[&&", indented
    arguments, "]"), so a constraint starts at a line that is not indented
    and does not start with "]"; the lines after it, until the next such
    line, are its own"""
    blocks = []
    for m in CORE_BLOCK.finditer(text or ''):
        cs = []
        for l in m.group(1).split('\n'):
            if not l:
                continue
            if cs and (l[0].isspace() or l.startswith(']')):
                cs[-1] += '\n' + l
            else:
                cs.append(l)
        blocks.append(cs)
    return blocks


def check_lit(d, problems, info):
    dd = default_dir(d)
    bw_dir, z3_dir = os.path.join(d, 'bw'), os.path.join(d, 'z3')
    sizes, times, reasons = [], [], collections.Counter()
    verdicts = collections.Counter()
    vs_z3 = collections.Counter()
    z3_found = collections.Counter()
    undecided, no_core = [], []
    for suite in ('opsem', 'opsem2'):
        base = answers(os.path.join(dd, f'answers-{suite}-smt-bw.txt'))
        bw = answers(os.path.join(bw_dir, f'answers-{suite}-smt-bw.txt'))
        z3 = answers(os.path.join(z3_dir, f'answers-{suite}-z3direct.txt'))
        if not base or not bw:
            problems.append(f'lit {suite}: no answers (default or with cores)')
            continue
        # -- C5: the same RUN lines, the same answers
        if set(base) != set(bw):
            problems.append(f'lit {suite}: RUN lines differ from the default run: '
                            f'{len(set(base) ^ set(bw))}')
        diff = [k for k in base if k in bw and base[k] != bw[k]]
        for k in diff[:5]:
            problems.append(f'lit {suite}: {k} answers {bw[k]} with cores, '
                            f'{base[k]} by default')
        if len(diff) > 5:
            problems.append(f'lit {suite}: {len(diff) - 5} more answers different')
        base_rc = answers_rc(os.path.join(dd, f'answers-{suite}-smt-bw.txt'))
        bw_rc = answers_rc(os.path.join(bw_dir, f'answers-{suite}-smt-bw.txt'))
        rc_diff = [k for k in base_rc if k in bw_rc and base_rc[k][1] != bw_rc[k][1]]
        for k in rc_diff[:5]:
            problems.append(f'lit {suite}: {k} exits {bw_rc[k][1]} with cores, '
                            f'{base_rc[k][1]} by default')
        ua = unexpanded(os.path.join(dd, f'answers-{suite}-smt-bw.txt'))
        ub = unexpanded(os.path.join(bw_dir, f'answers-{suite}-smt-bw.txt'))
        if ua != ub:
            problems.append(f'lit {suite}: {ub} RUN lines not expanded with cores, '
                            f'{ua} by default')
        a = lit_summary(dd, f'{suite}-smt-bw')
        b = lit_summary(bw_dir, f'{suite}-smt-bw')
        if a is None or a != b:
            problems.append(f'lit {suite}: lit results {b} with cores, {a} by default')
        log = read(os.path.join(bw_dir, f'{suite}-smt-bw.log')) or ''
        executed = [l for l in log.split('\n') if l.startswith('# executed command:')
                    and '--horn-bmc-solver=smt-bw' in l]
        without = [l for l in executed if '--log=bmc_core' not in l.split()]
        if not executed or without:
            problems.append(f'lit {suite}: {len(without)} of {len(executed)} smt-bw '
                            'commands without --log=bmc_core')
        # -- C6: a check file for each unsat RUN line, and only for those
        for k, ans in sorted(bw.items()):
            fname = k.replace('/', '_')
            out = read(os.path.join(bw_dir, 'out', suite, f'{fname}.out'))
            blocks = cores_in(out)
            text = read(os.path.join(bw_dir, 'check', fname))
            if ans != 'unsat':
                if text is not None:
                    problems.append(f'lit {suite}: {k} answers {ans} but has a check file')
                if blocks:
                    problems.append(f'lit {suite}: {k} answers {ans} but prints a core')
                continue
            if out is None:
                problems.append(f'lit {suite}: {k}: no output kept')
                continue
            errs = CORE_ERRORS.findall(out)
            if errs:
                problems.append(f'lit {suite}: {k}: error about cores: {errs[0]}')
            lines = (text or '').strip().split('\n') if text and text.strip() else []
            if len(lines) != 1:
                problems.append(f'lit {suite}: {k}: {len(lines)} check lines, not 1')
                continue
            m, n = CHECK_LINE.match(lines[0]), NO_CORE_LINE.match(lines[0])
            if m:
                verdicts[m.group(1)] += 1
                k_, n_ = int(m.group(2)), int(m.group(3))
                times.append(int(m.group(4)))
                if m.group(1) == 'CORE-SAT':
                    problems.append(f'lit {suite}: {k}: Z3 finds the core sat')
                if m.group(1) == 'CORE-UNKNOWN':
                    undecided.append(f'{k} ({k_} of {n_})')
                if len(blocks) != 1 or len(blocks[0]) != k_ or k_ < 1 or k_ > n_:
                    problems.append(f'lit {suite}: {k}: {lines[0]}, but the output has '
                                    f'{[len(b) for b in blocks]} core lines')
                sizes.append((k_, n_))
                zout = read(os.path.join(z3_dir, 'out', suite, f'{fname}.out'))
                zb = cores_in(zout)
                if zb and z3.get(k) == 'unsat':
                    z3_found[suite] += 1
                    kz = len(zb[0])
                    vs_z3['same size' if kz == k_ else
                          'smt-bw larger' if k_ > kz else 'smt-bw smaller'] += 1
                else:
                    vs_z3['no z3 core'] += 1
            elif n:
                verdicts['NO-CORE'] += 1
                reasons[n.group(2)] += 1
                times.append(int(n.group(1)))
                if blocks or 'no unsat core: ' + n.group(2) not in (out or ''):
                    problems.append(f'lit {suite}: {k}: NO-CORE, but a core or no warning')
                if n.group(2) not in NO_CORE_OK:
                    problems.append(f'lit {suite}: {k}: no core because {n.group(2)}')
                no_core.append(k)
            else:
                problems.append(f'lit {suite}: {k}: check line not understood: {lines[0]}')
    # -- (a check file of no RUN line of either suite)
    all_keys = set()
    for suite in ('opsem', 'opsem2'):
        all_keys |= {k.replace('/', '_') for k in
                     answers(os.path.join(bw_dir, f'answers-{suite}-smt-bw.txt'))}
    if os.path.isdir(os.path.join(bw_dir, 'check')):
        for f in sorted(set(os.listdir(os.path.join(bw_dir, 'check'))) - all_keys):
            problems.append(f'lit: check file {f} of no RUN line')
    unsat_lines = sum(verdicts.values())
    if verdicts['CORE-UNSAT'] == 0:
        problems.append('lit: no CORE-UNSAT at all')
    elif verdicts['CORE-UNSAT'] < 0.9 * unsat_lines:
        problems.append(f'lit: CORE-UNSAT on {verdicts["CORE-UNSAT"]} of {unsat_lines} '
                        'unsat RUN lines, under 90%')
    for suite in ('opsem', 'opsem2'):
        if z3_found[suite] == 0:
            problems.append(f'lit {suite}: no core of the direct Z3 engine found: '
                            'nothing compared')
    info.append(f'lit CORE-UNKNOWN (Z3 undecided in 60 s): {undecided or "none"}')
    info.append(f'lit NO-CORE: {no_core or "none"}')
    # -- constraints too large to print as a tree (BmcPass's placeholder)
    not_printed = 0
    for suite in ('opsem', 'opsem2'):
        od = os.path.join(bw_dir, 'out', suite)
        for f in (sorted(os.listdir(od)) if os.path.isdir(od) else []):
            for b in cores_in(read(os.path.join(od, f))):
                not_printed += sum(1 for l in b if l.startswith('(not printed: '))
    info.append(f'lit not printed: {not_printed} core constraints too large to print '
                'as a tree')
    smaller = sum(1 for k_, n_ in sizes if k_ < n_)
    tk, tn = sum(k_ for k_, _ in sizes), sum(n_ for _, n_ in sizes)
    info.append(f'lit cores: {dict(verdicts)}; NO-CORE reasons {dict(reasons)}')
    info.append(f'lit sizes: {len(sizes)} cores, {smaller} smaller than the formula, '
                f'{tk} of {tn} constraints in all; against the z3 engine {dict(vs_z3)}')
    info.append(f'lit times: {sum(times)} ms to get every core, at most '
                f'{max(times) if times else 0} ms')


def hand_run(d, name):
    """(answer, rc, CORE blocks, warning reasons, check-file text) of
    DIR/hand/NAME"""
    text = read(os.path.join(d, 'hand', f'{name}.log'))
    if text is None:
        return None
    ans = re.findall(r'^(sat|unsat|unknown)$', text, re.M)
    rc = re.findall(r'^rc (\d+)$', text, re.M)
    warn = re.findall(r'no unsat core: (.*)$', text, re.M)
    return (ans[-1] if ans else 'none', rc[-1] if rc else 'none', cores_in(text), warn,
            read(os.path.join(d, 'hand', f'{name}.check')))


def check_hand(d, problems, info):
    checked = []

    def expect(name, answer, core, check, warn=None, exit_code='0'):
        """core: True (a CORE block), False (none); check: a regex the
        check file must match, or None (no check file)"""
        r = hand_run(d, name)
        checked.append(name)
        if r is None:
            problems.append(f'hand {name}: no log')
            return None
        ans, rc, blocks, warns, text = r
        log = read(os.path.join(d, 'hand', f'{name}.log')) or ''
        errs = CORE_ERRORS.findall(log)
        if errs:
            problems.append(f'hand {name}: error about cores: {errs[0]}')
        if rc != exit_code:
            problems.append(f'hand {name}: exit {rc}, not {exit_code}')
        if ans != answer:
            problems.append(f'hand {name}: answers {ans}, not {answer}')
        if bool(blocks) != core or len(blocks) > 1 or (blocks and not blocks[0]):
            problems.append(f'hand {name}: {len(blocks)} CORE blocks')
        if check is None and text is not None:
            problems.append(f'hand {name}: a check file: {text.strip()}')
        if check is not None and not re.fullmatch(check, (text or '').strip()):
            problems.append(f'hand {name}: check file {text!r}, not {check}')
        if (warn is None) != (not warns) or (warn and warns != [warn]):
            problems.append(f'hand {name}: warnings {warns}, not {warn}')
        return r
    r = expect('cores-smt-bw', 'unsat', True, r'CORE-UNSAT \d+ of \d+ \d+ ms')
    if r and r[4]:
        m = CHECK_LINE.match(r[4].strip())
        if m and not int(m.group(2)) < int(m.group(3)):
            problems.append(f'hand cores-smt-bw: the core is the whole formula: {r[4].strip()}')
        if m:
            info.append(f'hand cores.c: smt-bw core {m.group(2)} of {m.group(3)}')
    expect('cores-smt-z3', 'unsat', False,
           r'NO-CORE \d+ ms this solver gives no cores of assertions',
           'this solver gives no cores of assertions')
    r = expect('cores-z3', 'unsat', True, None)
    if r and r[2]:
        info.append(f'hand cores.c: z3 engine core {len(r[2][0])}')
    expect('cores-nolog', 'unsat', False, None)
    expect('inc-sat', 'sat', False, None)
    expect('inc_safe', 'unsat', True, r'CORE-UNSAT \d+ of \d+ \d+ ms')
    for f in ('cores', 'inc_safe'):
        expect(f'{f}-prop', 'unsat', False,
               r'NO-CORE \d+ ms with cores on, the check answered unknown',
               'with cores on, the check answered unknown')
    # -- the check with cores on cannot finish: the limit (2 s) gives no core,
    # -- and the answer stays; with no limit, killed after 10 s, the answer
    # -- was printed before (124: killed)
    expect('cores_slow', 'unsat', False,
           r'NO-CORE 2\d\d\d ms with cores on, the check answered unknown',
           'with cores on, the check answered unknown')
    expect('cores_slow-killed', 'unsat', False, None, None, '124')
    # -- a constraint too large to print as a tree: a placeholder line in
    # -- each engine's core; and the direct engine's answer printed before
    # -- its slow core (killed after 60 s)
    for name, check in (('memset-bw', r'CORE-UNSAT \d+ of \d+ \d+ ms'), ('memset-z3', None)):
        r = expect(name, 'unsat', True, check)
        if r and r[2] and not any(l.startswith('(not printed: ') and
                                  l.endswith(' as a tree)') for l in r[2][0]):
            problems.append(f'hand {name}: no "(not printed: ...)" line in the core')
        if r and r[2] and max(len(l) for l in r[2][0]) > 1000000:
            problems.append(f'hand {name}: a core constraint over 1 MB')
    expect('memset-z3-killed', 'unsat', False, None, None, '124')
    # -- --horn-bmc-solver-timeout=2, smaller than the core's 60 s: it
    # -- applies; the check file is appended to; no core after unknown
    expect('cores_slow-solver', 'unsat', False,
           r'NO-CORE 2\d\d\d ms with cores on, the check answered unknown',
           'with cores on, the check answered unknown')
    expect('cores-append', 'unsat', True, r'earlier line\nCORE-UNSAT \d+ of \d+ \d+ ms')
    expect('calloc-unknown', 'unknown', False, None)
    info.append(f'hand: {len(checked)} runs checked')


def judge(d, quick):
    problems, info = [], []
    # -- the memory guard (scratch/memguard.sh) ran, and killed nothing
    guard = read(os.path.join(d, 'memguard.log'))
    if guard is None:
        problems.append('no memguard.log: the memory guard did not run')
    else:
        for line in [l for l in guard.split('\n') if l.startswith('KILLED')][:5]:
            problems.append('memory guard: ' + line[:200])
    if not quick:
        check_lit(d, problems, info)
    check_hand(d, problems, info)
    return problems, info


DELETE = object()


def doctored(d, rel, old, new, count=1):
    """a copy of d with old replaced by new in rel (count times; 0: all).
    old may instead be a function from the text to the doctored text, or
    None to create rel with new as its text, or DELETE to remove rel. With
    rel None, old is a function that doctors the copy's directory (False:
    it could not)"""
    tmp = tempfile.mkdtemp(prefix='cores-control-')
    dst = os.path.join(tmp, 'd')
    shutil.copytree(d, dst, ignore=shutil.ignore_patterns('*.xml', 'opsem2-patched'))
    if rel is None:
        if not old(dst):
            shutil.rmtree(tmp)
            return None
        return tmp, dst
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


def one_less_passed(text):
    """lit's summary with one test fewer passed"""
    m = re.search(r'Passed\s*:\s*(\d+)', text)
    if not m:
        return None
    return text[:m.start(1)] + str(int(m.group(1)) - 1) + text[m.end(1):]


def write(path, text):
    with open(path, 'w') as f:
        f.write(text)


def core_keys(d):
    """the opsem RUN lines (TEST#k, / as _) with CORE-UNSAT"""
    out = []
    for k in sorted(answers(os.path.join(d, 'bw', 'answers-opsem-smt-bw.txt'))):
        f = k.replace('/', '_')
        if (read(os.path.join(d, 'bw', 'check', f)) or '').startswith('CORE-UNSAT'):
            out.append(f)
    return out


def as_no_core(d, key, reason):
    """RUN line key of opsem made NO-CORE for reason: its check line, and
    its CORE block replaced by the warning; False if it has no core"""
    c = os.path.join(d, 'bw', 'check', key)
    o = os.path.join(d, 'bw', 'out', 'opsem', key + '.out')
    text = read(o)
    if read(c) is None or text is None or not CORE_BLOCK.search(text):
        return False
    write(c, f'NO-CORE 5 ms {reason}\n')
    write(o, CORE_BLOCK.sub('Warning: no unsat core: ' + reason, text, count=1))
    return True


def no_core_for(reason, every=False):
    """a control: the first (or every) opsem RUN line with a core made
    NO-CORE for reason"""
    def f(d):
        keys = core_keys(d)
        return bool(keys) and all(as_no_core(d, k, reason) for k in
                                  (keys if every else keys[:1]))
    return f


def with_core_error(d):
    """a control: the adapter's fallback error in the first core's output"""
    keys = core_keys(d)
    if not keys:
        return False
    o = os.path.join(d, 'bw', 'out', 'opsem', keys[0] + '.out')
    write(o, (read(o) or '') + 'error: Bitwuzla adapter: no unsat core from '
          'Bitwuzla (x); the core is every assertion\n')
    return True


def first_key(d, answer):
    """the first opsem RUN line (TEST#k, / as _) with that answer"""
    bw = answers(os.path.join(d, 'bw', 'answers-opsem-smt-bw.txt'))
    for k in sorted(bw):
        if bw[k] == answer:
            return k.replace('/', '_')
    return 'none'


def main():
    problems, info = judge(DIR, QUICK)
    for line in info:
        print('CORES ' + line)
    for p in problems:
        print('PROBLEM ' + p)

    controls = []
    if not QUICK:
        u, s = first_key(DIR, 'unsat'), first_key(DIR, 'sat')
        controls += [
            ('a core Z3 finds sat', f'bw/check/{u}', 'CORE-UNSAT', 'CORE-SAT'),
            ('an unsat RUN line without its check line', f'bw/check/{u}',
             lambda t: '', None),
            ('a check file for a sat RUN line', f'bw/check/{s}', None,
             'CORE-UNSAT 1 of 2 0 ms\n'),
            ('a core block missing', f'bw/out/opsem/{u}.out', 'CORE BEGIN', 'CORE BEGUN'),
            ('a core printed for a sat RUN line', f'bw/out/opsem/{s}.out', lambda t:
             t + 'CORE BEGIN\nx\nCORE END\n', None),
            ('an answer changed by cores', 'bw/answers-opsem-smt-bw.txt',
             "ans=['unsat']", "ans=['unknown']", 1),
            ('other lit results', 'bw/lit.log', one_less_passed, None),
            ('a command without --log=bmc_core', 'bw/opsem-smt-bw.log',
             drop_from_executed('--log=bmc_core'), None),
            ('no z3 engine core', 'z3/answers-opsem-z3direct.txt', lambda t: '', None),
            ('no core because the check answered sat', None,
             no_core_for('with cores on, the check answered sat'), None),
            ('no core because the core alone answered sat', None,
             no_core_for('the core alone answered sat'), None),
            ('no core because of an empty core', None,
             no_core_for('the solver gave an empty core'), None),
            ('too few cores (every opsem core NO-CORE unknown)', None,
             no_core_for('with cores on, the check answered unknown', every=True), None),
            ('the adapter fell back to every assertion', None, with_core_error, None),
            ('an exit code changed by cores', 'bw/answers-opsem-smt-bw.txt',
             "rc=0 ans=['unsat']", "rc=-11 ans=['unsat']", 1),
            ('a RUN line not expanded with cores', 'bw/answers-opsem-smt-bw.txt',
             lambda t: t + 'CANNOT-EXPAND x line 1 :: y\n', None),
        ]
    controls += [
        ('smt-bw gave no core', 'hand/cores-smt-bw.check',
         lambda t: re.sub(r'CORE-UNSAT.*', 'NO-CORE 0 ms the solver gave an empty core', t),
         None),
        ('the core is the whole formula', 'hand/cores-smt-bw.check',
         lambda t: re.sub(r'(\d+) of (\d+)', r'\2 of \2', t), None),
        ('smt-z3 printed a core', 'hand/cores-smt-z3.log', lambda t:
         t + 'CORE BEGIN\nx\nCORE END\n', None),
        ('a core without --log=bmc_core', 'hand/cores-nolog.check', None,
         'CORE-UNSAT 2 of 8 0 ms\n'),
        ('a core for sat', 'hand/inc-sat.log', lambda t: t + 'CORE BEGIN\nx\nCORE END\n',
         None),
        ('local search answered unknown', 'hand/cores-prop.log', '\nunsat\n', '\nunknown\n'),
        ('a core from local search', 'hand/inc_safe-prop.check',
         lambda t: 'CORE-UNSAT 2 of 7 0 ms\n', None),
        ('the z3 engine printed no core', 'hand/cores-z3.log', 'CORE BEGIN', 'CORE BEGUN'),
        ('a core from the slow check despite its limit', 'hand/cores_slow.check',
         lambda t: 'CORE-UNSAT 2 of 5 0 ms\n', None),
        ('the slow check ignored its limit', 'hand/cores_slow.check',
         lambda t: re.sub(r'NO-CORE \d+ ms', 'NO-CORE 60000 ms', t), None),
        ('the answer lost when killed in the core\'s check', 'hand/cores_slow-killed.log',
         lambda t: re.sub(r'^unsat$', '', t, flags=re.M), None),
        ('the solver limit ignored by the core\'s check', 'hand/cores_slow-solver.check',
         lambda t: re.sub(r'NO-CORE \d+ ms', 'NO-CORE 60000 ms', t), None),
        ('the check file overwritten', 'hand/cores-append.check', 'earlier line\n', ''),
        ('a core asked for after unknown', 'hand/calloc-unknown.check', None,
         'NO-CORE 0 ms the last answer was not unsat\n'),
        ('an error about cores in a hand run', 'hand/cores_slow.log', lambda t: t +
         'error: with cores on, the check answered sat after unsat without them: '
         'one of the two answers is wrong\n', None),
        ('a huge constraint printed in full', 'hand/memset-bw.log',
         lambda t: re.sub(r'\(not printed: [^\n]*', 'x' * 1000001, t), None),
        ('no placeholder in the z3 engine\'s core', 'hand/memset-z3.log',
         lambda t: re.sub(r'\(not printed: [^\n]*', '(a constraint)', t), None),
        ('the z3 engine\'s answer lost when killed in its core',
         'hand/memset-z3-killed.log', lambda t: re.sub(r'^unsat$', '', t, flags=re.M), None),
        ('the memory guard killed a seahorn', 'memguard.log', lambda t:
         t + 'KILLED 1 3100 MB (per-process) seahorn x.ll\n', None),
        ('the memory guard did not run', 'memguard.log', DELETE, None),
    ]
    base = set(problems)
    caught = 0
    for c in controls:
        name, rel, old, new = c[:4]
        made = doctored(DIR, rel, old, new, c[4] if len(c) > 4 else 0)
        if made is None:
            print(f'CORES control {name}: could not be made in {rel}: FAILED')
            continue
        tmp, dst = made
        p, _ = judge(dst, QUICK)
        shutil.rmtree(tmp)
        if set(p) - base:
            caught += 1
            print(f'CORES control {name}: FAILED (good)')
        else:
            print(f'CORES control {name}: passed (BAD)')
    print(f'CORES controls: {caught}/{len(controls)} failed as they should')
    ok = not problems and caught == len(controls)
    print('CORES PASS' if ok else 'CORES FAIL')
    sys.exit(0 if ok else 1)


main()
