#!/usr/bin/env python3
"""Judge scratch/run_itp.sh's results: interpolants (plan 3.4, criteria C3
to C6 of the journal entry
research-notes/journal/2026-12/2026-12-16-step-3.4-interpolants.md).

Usage: python3 -I scratch/check_itp.py DIR
  QUICK=1: only the part hand (what the planted bugs' runs make; no lit
  part, and no negative controls for it).

Parts:
  lit   (C5, C6) opsem and opsem2 with smt-bw and --log=bmc_itp, every RUN
        line rerun with --horn-bmc-check-itp:
        - every answer and exit code equals the default smt-bw run's, on the
          same RUN lines; as many lines could not be expanded; the lit
          results equal the default run's; every smt-bw command lit
          executed has --log=bmc_itp;
        - every RUN line answering unsat has a check file of one line,
          ITP-OK, ITP-UNKNOWN or NO-ITP (ITP-BAD is a problem; ITP-UNKNOWN
          is counted and listed); its output has an ITP block of N entries
          for ITP-OK N, and none, with the warning, for NO-ITP; no other RUN
          line has a check file or an ITP block;
        - NO-ITP only for an allowed reason (NO_ITP_OK): Bitwuzla refuses, a
          term SeaHorn cannot read, a check that ran out, or a formula of
          one block; any other reason is a problem, and so is any of the
          engine's errors about interpolants;
        - ITP-OK on at least 75% of opsem's unsat RUN lines, and on at least
          one of opsem2's;
        - reported, not judged: sequence lengths, NO-ITP reasons, entries
          too large to print, and the time.
  hand  (C3, C4) scratch/mwe/itp.c: smt-bw unsat with an ITP block and
        ITP-OK; smt-z3 unsat, no block, the warning and NO-ITP "this solver
        gives no interpolants"; the direct z3 engine unsat, no block, its
        warning, no check file; without --log=bmc_itp, unsat, no block, no
        check file; interpolants-algo=pudlak: ITP-OK. inc.c (sat): no block,
        no check file. muchang.gstr.ll: unsat, NO-ITP "Bitwuzla gives no
        interpolants: ...". cores_slow.c with --horn-bmc-itp-timeout=1 and
        with --horn-bmc-solver-timeout=2: unsat, NO-ITP after 1 to 2 s and
        2 to 3 s
        ("with interpolants on, the check answered unknown"); with no limit,
        killed after 10 s (exit 124), unsat on its output, no check file.
        itp.c with a check file holding a line: that line, then ITP-OK.
        calloc.02.ll RUN 1: unknown, no block, no check file. itp.c under
        local search alone: see ITP_PROP below. No hand run's output has an
        error about interpolants. Every other run exits 0.

Then negative controls: doctored copies of the data, each of which must add
a problem. Prints "ITP <part>: ..." lines, then ITP PASS or ITP FAIL (exit 1).
"""
import collections, os, re, shutil, sys, tempfile

DIR = sys.argv[1]
QUICK = os.environ.get('QUICK') == '1'
OK_LINE = re.compile(r'^ITP-OK (\d+) (\d+) ms$')
BAD_LINE = re.compile(r'^ITP-(BAD|UNKNOWN) (\d+) (.+)$')
NO_ITP_LINE = re.compile(r'^NO-ITP (\d+) ms (.+)$')
ITP_BLOCK = re.compile(r'^ITP BEGIN\n(.*?)^ITP END$', re.M | re.S)

# -- the only reasons for no interpolants in the lit run
NO_ITP_OK = re.compile(r'Bitwuzla gives no interpolants: .+|'
                       r'an interpolant has a term SeaHorn cannot read: .+|'
                       r'with interpolants on, the check answered unknown|'
                       r'confirming increment \d+ answered unknown|'
                       r'the formula has fewer than two blocks')
# -- errors of the engine about interpolants
ITP_ERRORS = re.compile(r'one of the two answers is wrong|interpolants are wrong|'
                        r'which is not in both sides')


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


def itps_in(text):
    """the ITP blocks of an output, each a list of its entries. An entry
    starts with "after "; Expr's printer may write it over several lines"""
    blocks = []
    for m in ITP_BLOCK.finditer(text or ''):
        es = []
        for l in m.group(1).split('\n'):
            if not l:
                continue
            if l.startswith('after '):
                es.append(l)
            elif es:
                es[-1] += '\n' + l
            else:
                es.append(l)
        blocks.append(es)
    return blocks


def check_lit(d, problems, info):
    dd = default_dir(d)
    bw_dir = os.path.join(d, 'bw')
    lengths, times, reasons = [], [], collections.Counter()
    verdicts = {s: collections.Counter() for s in ('opsem', 'opsem2')}
    undecided, no_itp = [], []
    for suite in ('opsem', 'opsem2'):
        base = answers(os.path.join(dd, f'answers-{suite}-smt-bw.txt'))
        bw = answers(os.path.join(bw_dir, f'answers-{suite}-smt-bw.txt'))
        if not base or not bw:
            problems.append(f'lit {suite}: no answers (default or with interpolants)')
            continue
        # -- C5: the same RUN lines, answers and exit codes
        if set(base) != set(bw):
            problems.append(f'lit {suite}: RUN lines differ from the default run: '
                            f'{len(set(base) ^ set(bw))}')
        diff = [k for k in base if k in bw and base[k] != bw[k]]
        for k in diff[:5]:
            problems.append(f'lit {suite}: {k} answers {bw[k]} with interpolants, '
                            f'{base[k]} by default')
        if len(diff) > 5:
            problems.append(f'lit {suite}: {len(diff) - 5} more answers different')
        base_rc = answers_rc(os.path.join(dd, f'answers-{suite}-smt-bw.txt'))
        bw_rc = answers_rc(os.path.join(bw_dir, f'answers-{suite}-smt-bw.txt'))
        rc_diff = [k for k in base_rc if k in bw_rc and base_rc[k][1] != bw_rc[k][1]]
        for k in rc_diff[:5]:
            problems.append(f'lit {suite}: {k} exits {bw_rc[k][1]} with interpolants, '
                            f'{base_rc[k][1]} by default')
        ua = unexpanded(os.path.join(dd, f'answers-{suite}-smt-bw.txt'))
        ub = unexpanded(os.path.join(bw_dir, f'answers-{suite}-smt-bw.txt'))
        if ua != ub:
            problems.append(f'lit {suite}: {ub} RUN lines not expanded with '
                            f'interpolants, {ua} by default')
        a = lit_summary(dd, f'{suite}-smt-bw')
        b = lit_summary(bw_dir, f'{suite}-smt-bw')
        if a is None or a != b:
            problems.append(f'lit {suite}: lit results {b} with interpolants, {a} by '
                            'default')
        log = read(os.path.join(bw_dir, f'{suite}-smt-bw.log')) or ''
        executed = [l for l in log.split('\n') if l.startswith('# executed command:')
                    and '--horn-bmc-solver=smt-bw' in l]
        without = [l for l in executed if '--log=bmc_itp' not in l.split()]
        if not executed or without:
            problems.append(f'lit {suite}: {len(without)} of {len(executed)} smt-bw '
                            'commands without --log=bmc_itp')
        # -- C6: a check file for each unsat RUN line, and only for those
        for k, ans in sorted(bw.items()):
            fname = k.replace('/', '_')
            out = read(os.path.join(bw_dir, 'out', suite, f'{fname}.out'))
            blocks = itps_in(out)
            text = read(os.path.join(bw_dir, 'check', fname))
            if ans != 'unsat':
                if text is not None:
                    problems.append(f'lit {suite}: {k} answers {ans} but has a check file')
                if blocks:
                    problems.append(f'lit {suite}: {k} answers {ans} but prints '
                                    'interpolants')
                continue
            if out is None:
                problems.append(f'lit {suite}: {k}: no output kept')
                continue
            errs = ITP_ERRORS.findall(out)
            if errs:
                problems.append(f'lit {suite}: {k}: error about interpolants: {errs[0]}')
            lines = (text or '').strip().split('\n') if text and text.strip() else []
            if len(lines) != 1:
                problems.append(f'lit {suite}: {k}: {len(lines)} check lines, not 1')
                continue
            m, b_, n = OK_LINE.match(lines[0]), BAD_LINE.match(lines[0]), \
                NO_ITP_LINE.match(lines[0])
            if m:
                verdicts[suite]['ITP-OK'] += 1
                n_ = int(m.group(1))
                times.append(int(m.group(2)))
                lengths.append(n_)
                if len(blocks) != 1 or len(blocks[0]) != n_ or n_ < 1:
                    problems.append(f'lit {suite}: {k}: {lines[0]}, but the output has '
                                    f'{[len(x) for x in blocks]} entries')
            elif b_:
                verdicts[suite]['ITP-' + b_.group(1)] += 1
                if b_.group(1) == 'BAD':
                    problems.append(f'lit {suite}: {k}: Z3 rejects an interpolant: '
                                    f'{lines[0]}')
                else:
                    undecided.append(f'{k} ({lines[0]})')
                if len(blocks) != 1:
                    problems.append(f'lit {suite}: {k}: {lines[0]}, but '
                                    f'{len(blocks)} ITP blocks')
            elif n:
                verdicts[suite]['NO-ITP'] += 1
                reasons[re.sub(r': .*', ': ...', n.group(2))] += 1
                times.append(int(n.group(1)))
                if blocks or 'no interpolants: ' + n.group(2) not in out:
                    problems.append(f'lit {suite}: {k}: NO-ITP, but interpolants or '
                                    'no warning')
                if not NO_ITP_OK.fullmatch(n.group(2)):
                    problems.append(f'lit {suite}: {k}: no interpolants because '
                                    f'{n.group(2)}')
                no_itp.append(f'{k} ({n.group(2)[:70]})')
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
    op = verdicts['opsem']
    if op['ITP-OK'] < 0.75 * sum(op.values()) or op['ITP-OK'] == 0:
        problems.append(f'lit opsem: ITP-OK on {op["ITP-OK"]} of {sum(op.values())} '
                        'unsat RUN lines, under 75%')
    if verdicts['opsem2']['ITP-OK'] == 0:
        problems.append('lit opsem2: no ITP-OK')
    not_printed = 0
    for suite in ('opsem', 'opsem2'):
        od = os.path.join(bw_dir, 'out', suite)
        for f in (sorted(os.listdir(od)) if os.path.isdir(od) else []):
            for blk in itps_in(read(os.path.join(od, f))):
                not_printed += sum(1 for e in blk if '(not printed: ' in e)
    info.append(f'lit verdicts: opsem {dict(op)}, opsem2 {dict(verdicts["opsem2"])}')
    info.append(f'lit NO-ITP reasons: {dict(reasons) or "none"}')
    info.append(f'lit ITP-UNKNOWN (Z3 undecided in 60 s): {undecided or "none"}')
    info.append(f'lit NO-ITP: {no_itp or "none"}')
    info.append(f'lit lengths: {len(lengths)} sequences, {sum(lengths)} interpolants, '
                f'at most {max(lengths) if lengths else 0}; {not_printed} too large '
                'to print as a tree')
    info.append(f'lit times: {sum(times)} ms in all, at most '
                f'{max(times) if times else 0} ms')


def hand_run(d, name):
    """(answer, rc, ITP blocks, warning reasons, check-file text) of
    DIR/hand/NAME"""
    text = read(os.path.join(d, 'hand', f'{name}.log'))
    if text is None:
        return None
    ans = re.findall(r'^(sat|unsat|unknown)$', text, re.M)
    rc = re.findall(r'^rc (\d+)$', text, re.M)
    warn = re.findall(r'no interpolants: (.*)$', text, re.M)
    return (ans[-1] if ans else 'none', rc[-1] if rc else 'none', itps_in(text), warn,
            read(os.path.join(d, 'hand', f'{name}.check')))


# -- itp.c under local search alone: the first check's answer, and the check
# -- line (None: no check file). Set from the first run (plan 3.4, 2026-12-17):
# -- local search alone does not prove unsat (it stops at its step limit), so
# -- the answer is unknown and no interpolants are asked for
ITP_PROP = ('unknown', None, None)


def check_hand(d, problems, info):
    checked = []

    def expect(name, answer, block, check, warn=None, exit_code='0'):
        """block: True (an ITP block), False (none); check: a regex the check
        file must match, or None (no check file); warn: a regex the warning
        must match, or None (no warning)"""
        r = hand_run(d, name)
        checked.append(name)
        if r is None:
            problems.append(f'hand {name}: no log')
            return None
        ans, rc, blocks, warns, text = r
        log = read(os.path.join(d, 'hand', f'{name}.log')) or ''
        errs = ITP_ERRORS.findall(log)
        if errs:
            problems.append(f'hand {name}: error about interpolants: {errs[0]}')
        if rc != exit_code:
            problems.append(f'hand {name}: exit {rc}, not {exit_code}')
        if ans != answer:
            problems.append(f'hand {name}: answers {ans}, not {answer}')
        if bool(blocks) != block or len(blocks) > 1 or (blocks and not blocks[0]):
            problems.append(f'hand {name}: {len(blocks)} ITP blocks')
        if check is None and text is not None:
            problems.append(f'hand {name}: a check file: {text.strip()}')
        if check is not None and not re.fullmatch(check, (text or '').strip()):
            problems.append(f'hand {name}: check file {text!r}, not {check}')
        if (warn is None) != (not warns) or \
                (warn and (len(warns) != 1 or not re.fullmatch(warn, warns[0]))):
            problems.append(f'hand {name}: warnings {warns}, not {warn}')
        # -- the answer is printed (flushed) before anything about
        # -- interpolants, so a run stopped in their checks keeps it
        lines = log.split('\n')
        first_ans = next((i for i, l in enumerate(lines)
                          if re.fullmatch(r'sat|unsat|unknown', l)), None)
        first_itp = next((i for i, l in enumerate(lines)
                          if 'no interpolants: ' in l or l == 'ITP BEGIN'), None)
        if first_ans is not None and first_itp is not None and first_itp < first_ans:
            problems.append(f'hand {name}: interpolant output before the answer')
        return r
    ok = r'ITP-OK \d+ \d+ ms'
    r = expect('itp-smt-bw', 'unsat', True, ok)
    # -- the first interpolant follows the function's first block
    if r and r[2] and not r[2][0][0].startswith('after main@entry: '):
        problems.append(f'hand itp-smt-bw: the first interpolant follows '
                        f'{r[2][0][0].split(":")[0]}, not main@entry')
    if r and r[2]:
        info.append(f'hand itp.c: {len(r[2][0])} interpolants: ' +
                    ' | '.join(e.replace('\n', ' ')[:120] for e in r[2][0]))
    expect('itp-smt-z3', 'unsat', False, r'NO-ITP \d+ ms this solver gives no interpolants',
           r'this solver gives no interpolants')
    expect('itp-z3', 'unsat', False, None,
           r'the z3 engine gives none \(use --horn-bmc-solver=smt-bw\)')
    expect('itp-nolog', 'unsat', False, None)
    expect('inc-sat', 'sat', False, None)
    expect('itp-pudlak', 'unsat', True, ok)
    expect('gstr-refused', 'unsat', False,
           r'NO-ITP \d+ ms Bitwuzla gives no interpolants: .+',
           r'Bitwuzla gives no interpolants: .+')
    unk = 'with interpolants on, the check answered unknown'
    expect('slow', 'unsat', False, r'NO-ITP 1\d\d\d ms ' + unk, unk)
    expect('slow-solver', 'unsat', False, r'NO-ITP 2\d\d\d ms ' + unk, unk)
    expect('slow-killed', 'unsat', False, None, None, '124')
    expect('itp-append', 'unsat', True, r'earlier line\n' + ok)
    expect('calloc-unknown', 'unknown', False, None)
    expect('itp-prop', ITP_PROP[0], False, ITP_PROP[1], ITP_PROP[2])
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
    tmp = tempfile.mkdtemp(prefix='itp-control-')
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


def ok_keys(d, suite='opsem'):
    """the RUN lines of suite (TEST#k, / as _) with ITP-OK"""
    out = []
    for k in sorted(answers(os.path.join(d, 'bw', f'answers-{suite}-smt-bw.txt'))):
        f = k.replace('/', '_')
        if (read(os.path.join(d, 'bw', 'check', f)) or '').startswith('ITP-OK'):
            out.append(f)
    return out


def as_no_itp(d, key, reason, suite='opsem'):
    """RUN line key made NO-ITP for reason: its check line, and its ITP block
    replaced by the warning; False if it has none"""
    c = os.path.join(d, 'bw', 'check', key)
    o = os.path.join(d, 'bw', 'out', suite, key + '.out')
    text = read(o)
    if read(c) is None or text is None or not ITP_BLOCK.search(text):
        return False
    write(c, f'NO-ITP 5 ms {reason}\n')
    write(o, ITP_BLOCK.sub('Warning: no interpolants: ' + reason, text, count=1))
    return True


def no_itp_for(reason, every=False, suite='opsem'):
    """a control: the first (or every) RUN line of suite with ITP-OK made
    NO-ITP for reason"""
    def f(d):
        keys = ok_keys(d, suite)
        return bool(keys) and all(as_no_itp(d, k, reason, suite) for k in
                                  (keys if every else keys[:1]))
    return f


def with_itp_error(d):
    """a control: the engine's error about a wrong interpolant in the first
    ITP-OK output"""
    keys = ok_keys(d)
    if not keys:
        return False
    o = os.path.join(d, 'bw', 'out', 'opsem', keys[0] + '.out')
    write(o, (read(o) or '') + 'error: the solver\'s interpolants are wrong: the '
          'one before increment 1 with it does not imply the one after: no '
          'interpolants are given\n')
    return True


def block_missing(d):
    """a control: the first ITP-OK output without its ITP block"""
    keys = ok_keys(d)
    if not keys:
        return False
    o = os.path.join(d, 'bw', 'out', 'opsem', keys[0] + '.out')
    write(o, (read(o) or '').replace('ITP BEGIN', 'ITP BEGUN'))
    return True


def one_entry_less(d):
    """a control: the first ITP-OK output with an entry of its block gone"""
    for k in ok_keys(d):
        o = os.path.join(d, 'bw', 'out', 'opsem', k + '.out')
        text = read(o) or ''
        m = ITP_BLOCK.search(text)
        if m and m.group(1).startswith('after '):
            body = m.group(1)
            i = body.find('after ')
            j = body.find('\nafter ', i + 1)
            body = body[:i] + (body[j + 1:] if j >= 0 else '')
            write(o, text[:m.start(1)] + body + text[m.end(1):])
            return True
    return False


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
        print('ITP ' + line)
    for p in problems:
        print('PROBLEM ' + p)

    controls = []
    if not QUICK:
        u, s = first_key(DIR, 'unsat'), first_key(DIR, 'sat')
        controls += [
            ('an interpolant Z3 rejects', f'bw/check/{u}',
             lambda t: re.sub(r'^(ITP-OK|NO-ITP).*', 'ITP-BAD 0 A does not imply it', t),
             None),
            ('an unsat RUN line without its check line', f'bw/check/{u}',
             lambda t: '', None),
            ('a check file for a sat RUN line', f'bw/check/{s}', None,
             'ITP-OK 1 0 ms\n'),
            ('an ITP block missing', None, block_missing, None),
            ('an entry missing from a block', None, one_entry_less, None),
            ('interpolants printed for a sat RUN line', f'bw/out/opsem/{s}.out', lambda t:
             t + 'ITP BEGIN\nafter main@x: true\nITP END\n', None),
            ('an answer changed by interpolants', 'bw/answers-opsem-smt-bw.txt',
             "ans=['unsat']", "ans=['unknown']", 1),
            ('an exit code changed by interpolants', 'bw/answers-opsem-smt-bw.txt',
             "rc=0 ans=['unsat']", "rc=-11 ans=['unsat']", 1),
            ('a RUN line not expanded with interpolants', 'bw/answers-opsem-smt-bw.txt',
             lambda t: t + 'CANNOT-EXPAND x line 1 :: y\n', None),
            ('other lit results', 'bw/lit.log', one_less_passed, None),
            ('a command without --log=bmc_itp', 'bw/opsem-smt-bw.log',
             drop_from_executed('--log=bmc_itp'), None),
            ('no interpolants because the check answered sat', None,
             no_itp_for('with interpolants on, the check answered sat'), None),
            ('no interpolants because a confirmation answered sat', None,
             no_itp_for('confirming increment 0 answered sat'), None),
            ('no interpolants because one was not over shared constants', None,
             no_itp_for('interpolant 0 uses a constant that is not in both sides'), None),
            ('too few interpolants (every opsem one NO-ITP)', None,
             no_itp_for('with interpolants on, the check answered unknown', every=True),
             None),
            ('none in opsem2', None,
             no_itp_for('with interpolants on, the check answered unknown', every=True,
                        suite='opsem2'), None),
            ('an error about a wrong interpolant', None, with_itp_error, None),
        ]
    controls += [
        ('smt-bw gave none', 'hand/itp-smt-bw.check',
         lambda t: re.sub(r'ITP-OK.*', 'NO-ITP 0 ms the formula has fewer than two blocks',
                          t), None),
        ('smt-z3 printed interpolants', 'hand/itp-smt-z3.log', lambda t:
         t + 'ITP BEGIN\nafter main@x: true\nITP END\n', None),
        ('the first interpolant after another block', 'hand/itp-smt-bw.log',
         lambda t: t.replace('after main@entry: ', 'after main@.lr.ph: ', 1), None),
        ('the answer after the z3 engine\'s warning', 'hand/itp-z3.log',
         lambda t: re.sub(r'^(unsat)\n(.*no interpolants: [^\n]*)$', r'\2\n\1', t,
                          count=1, flags=re.M), None),
        ('the z3 engine gave no warning', 'hand/itp-z3.log',
         lambda t: re.sub(r'no interpolants: [^\n]*', '', t), None),
        ('interpolants without --log=bmc_itp', 'hand/itp-nolog.check', None,
         'ITP-OK 2 0 ms\n'),
        ('interpolants for sat', 'hand/inc-sat.log', lambda t:
         t + 'ITP BEGIN\nafter main@x: true\nITP END\n', None),
        ('pudlak gave none', 'hand/itp-pudlak.check',
         lambda t: re.sub(r'ITP-OK.*', 'NO-ITP 0 ms Bitwuzla gives no interpolants: x', t),
         None),
        ('interpolants where Bitwuzla refuses', 'hand/gstr-refused.check',
         lambda t: 'ITP-OK 3 0 ms\n', None),
        ('interpolants from the slow check despite its limit', 'hand/slow.check',
         lambda t: 'ITP-OK 2 0 ms\n', None),
        ('the slow check ignored its limit', 'hand/slow.check',
         lambda t: re.sub(r'NO-ITP \d+ ms', 'NO-ITP 60000 ms', t), None),
        ('the solver limit ignored by the check', 'hand/slow-solver.check',
         lambda t: re.sub(r'NO-ITP \d+ ms', 'NO-ITP 60000 ms', t), None),
        ('the answer lost when killed in the check', 'hand/slow-killed.log',
         lambda t: re.sub(r'^unsat$', '', t, flags=re.M), None),
        ('the check file overwritten', 'hand/itp-append.check', 'earlier line\n', ''),
        ('interpolants asked for after unknown', 'hand/calloc-unknown.check', None,
         'NO-ITP 0 ms the last answer was not unsat\n'),
        ('interpolants from local search', None,
         lambda d: write(os.path.join(d, 'hand', 'itp-prop.check'),
                         'ITP-OK 2 0 ms\n') or True, None),
        ('an error about interpolants in a hand run', 'hand/slow.log', lambda t: t +
         'error: with interpolants on, the check answered sat after unsat without '
         'them: one of the two answers is wrong\n', None),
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
            print(f'ITP control {name}: could not be made in {rel}: FAILED')
            continue
        tmp, dst = made
        p, _ = judge(dst, QUICK)
        shutil.rmtree(tmp)
        if set(p) - base:
            caught += 1
            print(f'ITP control {name}: FAILED (good)')
        else:
            print(f'ITP control {name}: passed (BAD)')
    print(f'ITP controls: {caught}/{len(controls)} failed as they should')
    ok = not problems and caught == len(controls)
    print('ITP PASS' if ok else 'ITP FAIL')
    sys.exit(0 if ok else 1)


main()
