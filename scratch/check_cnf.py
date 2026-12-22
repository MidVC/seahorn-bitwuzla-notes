#!/usr/bin/env python3
"""Judge scratch/run_cnf.sh's results: CNF and AIGER export (plan 3.5,
criteria C3 to C6 of the journal entry
research-notes/journal/2026-12/2026-12-17-step-3.5-cnf-aiger.md).

Usage: python3 -I scratch/check_cnf.py DIR
  QUICK=1: only the part hand (what the planted bugs' runs make; no lit
  part, and no negative controls for it).
       python3 -I scratch/check_cnf.py --aiger FILE OUT.cnf
  reads AIGER FILE (ASCII aag or binary aig, no latches) with this file's
  own reader, writes its clauses to OUT.cnf (each AND gate as three
  clauses, each output as a unit clause, the constant as a variable forced
  false) and prints "read: M I L O A". run_cnf.sh gives OUT.cnf to z3, so
  the AIGER files are checked by code other than SeaHorn's.

Parts:
  lit   (C5, C6) opsem and opsem2 with smt-bw and --horn-bw-check-bitblast,
        from BUILD/run-aiger/bin, every RUN line rerun with a check file:
        - every answer and exit code equals the default smt-bw run's, on the
          same RUN lines; as many lines could not be expanded; the lit
          results equal the default run's; every smt-bw command lit
          executed has --horn-bw-check-bitblast and is run-aiger's;
        - every RUN line that answers has a check file of exactly two lines,
          one CNF line (CNF-OK, CNF-BAD, CNF-UNKNOWN or NO-CNF) then one
          AIGER line (AIG-...); a RUN line without an answer has none.
          CNF-BAD and AIG-BAD are problems; CNF-UNKNOWN and AIG-UNKNOWN
          are counted and listed;
        - a check line's ANSWER is the RUN line's when that is sat or unsat;
        - NO-CNF and NO-AIG only for a listed reason (NO_FILE_OK); every
          CNF-OK has an AIG-OK; a NO-AIG line gives the NO-CNF line's
          reason; no output has an error of the engine about it;
        - CNF-OK on at least 20% of opsem's RUN lines, and on at least one
          of opsem2's;
        - reported, not judged: kinds, reasons, sizes and the time.
  hand  (C3, C4) see check_hand below: each run's answer, exit code,
        messages, check file and files, z3 -dimacs on each file kept, and
        no temporary bit-blast directory left in its TMPDIR.

Then negative controls: doctored copies of the data, each of which must add
a problem. Prints "CNF <part>: ..." lines, then CNF PASS or CNF FAIL (exit 1).
"""
import collections, os, re, shutil, sys, tempfile

CHECK_LINE = re.compile(r'^(CNF|AIG)-(OK|BAD|UNKNOWN) (\d+) (\d+) (exact|decided) '
                        r'(sat|unsat|unknown) (\d+) ms(: .*)?$')
NO_LINE = re.compile(r'^NO-(CNF|AIG) (\d+) ms (.+)$')
# -- the only reasons for no file in the lit run (the design's list; the
# -- second is the design's "did not bit-blast" when the check did not
# -- decide)
NO_FILE_OK = re.compile(r'Bitwuzla decided the formula without bit-blasting it '
                        r'\(while preprocessing, or by local search\)|'
                        r'Bitwuzla stopped before bit-blasting the formula '
                        r'\(its check answered unknown\)|'
                        r'the formula has arrays, functions or quantifiers, so the '
                        r'file is only the last abstraction Bitwuzla solved, and its '
                        r'check answered unknown')
# -- errors of the engine about the bit-blasted formula
ENGINE_ERRORS = re.compile(r'one of the two answers is wrong|cannot write |'
                           r'cannot open |cannot move |Bitwuzla\'s CNF has no header')
NO_AIGER = 'this Bitwuzla was built without AIGER support (meson option aiger)'


# ---------------------------------------------------------------- AIGER


def read_aiger(path):
    """(header (M, I, L, O, A), outputs, ands [(lhs, rhs0, rhs1)]) of an
    AIGER file, or raise ValueError"""
    with open(path, 'rb') as f:
        data = f.read()
    nl = data.find(b'\n')
    if nl < 0:
        raise ValueError('no header line')
    head = data[:nl].decode('ascii', 'replace').split()
    if len(head) < 6 or head[0] not in ('aag', 'aig'):
        raise ValueError(f'bad header {head}')
    try:
        m, i, l, o, a = (int(x) for x in head[1:6])
    except ValueError:
        raise ValueError(f'bad header {head}')
    if any(int(x) != 0 for x in head[6:]):
        raise ValueError(f'properties of AIGER 1.9 in the header {head}')
    if l != 0:
        raise ValueError(f'{l} latches')
    pos = nl + 1

    def line():
        nonlocal pos
        e = data.find(b'\n', pos)
        if e < 0:
            raise ValueError('file ends early')
        s = data[pos:e].decode('ascii', 'replace')
        pos = e + 1
        return [int(x) for x in s.split()]

    ands, outputs, inputs = [], [], []
    if head[0] == 'aag':
        for _ in range(i):
            (x,) = line()
            inputs.append(x)
        for _ in range(o):
            (x,) = line()
            outputs.append(x)
        for _ in range(a):
            g = line()
            if len(g) != 3:
                raise ValueError(f'bad AND line {g}')
            ands.append(tuple(g))
    else:
        if m != i + l + a:
            raise ValueError(f'binary file with M {m} != I + L + A')
        inputs = [2 * (k + 1) for k in range(i)]
        for _ in range(o):
            (x,) = line()
            outputs.append(x)

        def varint():
            nonlocal pos
            x, shift = 0, 0
            while True:
                if pos >= len(data):
                    raise ValueError('file ends inside an AND gate')
                b = data[pos]
                pos += 1
                x |= (b & 0x7f) << shift
                if not b & 0x80:
                    return x
                shift += 7
        for k in range(a):
            lhs = 2 * (i + l + k + 1)
            d0 = varint()
            d1 = varint()
            r0 = lhs - d0
            r1 = r0 - d1
            if not (0 <= r1 <= r0 < lhs):
                raise ValueError(f'bad deltas at gate {k}')
            ands.append((lhs, r0, r1))
    defined = set()
    for x in inputs:
        if x % 2 or x // 2 == 0 or x // 2 > m or x in defined:
            raise ValueError(f'bad input {x}')
        defined.add(x)
    for lhs, r0, r1 in ands:
        if lhs % 2 or lhs // 2 == 0 or lhs // 2 > m or lhs in defined:
            raise ValueError(f'bad AND output {lhs}')
        defined.add(lhs)
    for lhs, r0, r1 in ands:
        for r in (r0, r1):
            if r > 1 and (r & ~1) not in defined:
                raise ValueError(f'AND {lhs} uses undefined {r}')
    for x in outputs:
        if x > 1 and (x & ~1) not in defined:
            raise ValueError(f'output {x} undefined')
    return (m, i, l, o, a), outputs, ands


def aiger_to_dimacs(path, out):
    (m, i, l, o, a), outputs, ands = read_aiger(path)
    false_var = m + 1

    def lit(x):
        v = x // 2 if x > 1 else false_var
        sign = (x % 2 == 1) if x > 1 else (x == 1)
        return -v if sign else v
    clauses = [[-false_var]]
    for lhs, r0, r1 in ands:
        g, b, c = lit(lhs), lit(r0), lit(r1)
        clauses += [[-g, b], [-g, c], [g, -b, -c]]
    clauses += [[lit(x)] for x in outputs]
    with open(out, 'w') as f:
        f.write(f'p cnf {false_var} {len(clauses)}\n')
        for c in clauses:
            f.write(' '.join(map(str, c)) + ' 0\n')
    return m, i, l, o, a


# ---------------------------------------------------------------- judging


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
    return len(re.findall(r'^(CANNOT-EXPAND|SUBST-MISMATCH) ', read(path) or '', re.M))


def lit_summary(d, tag):
    m = re.search(r'^' + re.escape(tag) + r' \| seahorn/sea commands: (\d+), '
                  r'with solver flag: (\d+) \| (.*)$', read(os.path.join(d, 'lit.log')) or '',
                  re.M)
    if not m:
        return None
    return re.sub(r'\s+', ' ', m.group(3)).strip()


def default_dir(d):
    p = (read(os.path.join(d, 'default-dir')) or '').strip()
    return p if p else os.path.join(d, 'default')


def check_lines(text):
    """the lines of a check file (none: [])"""
    return [l for l in (text or '').split('\n') if l.strip()]


def judge_pair(where, lines, answer, problems, tally):
    """two check lines (CNF, AIG) of a run that answered `answer`. Returns
    (cnf verdict, aig verdict); verdict OK|BAD|UNKNOWN|NO"""
    if len(lines) != 2:
        problems.append(f'{where}: {len(lines)} check lines, not 2')
        return None, None
    out = []
    reasons = {}
    for kind, l in zip(('CNF', 'AIG'), lines):
        m, n = CHECK_LINE.match(l), NO_LINE.match(l)
        if m and m.group(1) == kind:
            v = m.group(2)
            tally[f'{kind}-{v}'] += 1
            tally[f'{kind} {m.group(5)}'] += 1
            if v == 'BAD':
                problems.append(f'{where}: Z3 disagrees with the file: {l}')
            if answer in ('sat', 'unsat') and m.group(6) != answer:
                problems.append(f'{where}: {l}, but the run answered {answer}')
            out.append(v)
            if kind == 'CNF':
                tally['vars'] = max(tally['vars'], int(m.group(3)))
                tally['clauses'] = max(tally['clauses'], int(m.group(4)))
            tally['ms'] += int(m.group(7))
        elif n and n.group(1) == kind:
            tally[f'NO-{kind}'] += 1
            reasons[kind] = n.group(3)
            if kind == 'CNF':
                tally['ms'] += int(n.group(2))
                tally['reason: ' + n.group(3)] += 1
            if not NO_FILE_OK.fullmatch(n.group(3)):
                problems.append(f'{where}: no {kind} file because {n.group(3)}')
            out.append('NO')
        else:
            problems.append(f'{where}: {kind} line not understood: {l}')
            out.append(None)
    if out[0] == 'OK' and out[1] != 'OK':
        problems.append(f'{where}: CNF-OK but {lines[1]}')
    if 'AIG' in reasons and reasons.get('CNF') != reasons['AIG']:
        problems.append(f'{where}: NO-AIG for another reason than the CNF line\'s')
    return out[0], out[1]


def check_lit(d, problems, info):
    dd = default_dir(d)
    bw_dir = os.path.join(d, 'bw')
    tally = collections.Counter()
    per_suite = {s: collections.Counter() for s in ('opsem', 'opsem2')}
    undecided = []
    for suite in ('opsem', 'opsem2'):
        base = answers(os.path.join(dd, f'answers-{suite}-smt-bw.txt'))
        bw = answers(os.path.join(bw_dir, f'answers-{suite}-smt-bw.txt'))
        if not base or not bw:
            problems.append(f'lit {suite}: no answers (default or with the check)')
            continue
        # -- C5: the same RUN lines, answers and exit codes
        if set(base) != set(bw):
            problems.append(f'lit {suite}: RUN lines differ from the default run: '
                            f'{len(set(base) ^ set(bw))}')
        diff = [k for k in base if k in bw and base[k] != bw[k]]
        for k in diff[:5]:
            problems.append(f'lit {suite}: {k} answers {bw[k]} with the check, '
                            f'{base[k]} by default')
        if len(diff) > 5:
            problems.append(f'lit {suite}: {len(diff) - 5} more answers different')
        base_rc = answers_rc(os.path.join(dd, f'answers-{suite}-smt-bw.txt'))
        bw_rc = answers_rc(os.path.join(bw_dir, f'answers-{suite}-smt-bw.txt'))
        rc_diff = [k for k in base_rc if k in bw_rc and base_rc[k][1] != bw_rc[k][1]]
        for k in rc_diff[:5]:
            problems.append(f'lit {suite}: {k} exits {bw_rc[k][1]} with the check, '
                            f'{base_rc[k][1]} by default')
        ua = unexpanded(os.path.join(dd, f'answers-{suite}-smt-bw.txt'))
        ub = unexpanded(os.path.join(bw_dir, f'answers-{suite}-smt-bw.txt'))
        if ua != ub:
            problems.append(f'lit {suite}: {ub} RUN lines not expanded with the check, '
                            f'{ua} by default')
        a = lit_summary(dd, f'{suite}-smt-bw')
        b = lit_summary(bw_dir, f'{suite}-smt-bw')
        if a is None or a != b:
            problems.append(f'lit {suite}: lit results {b} with the check, {a} by '
                            'default')
        log = read(os.path.join(bw_dir, f'{suite}-smt-bw.log')) or ''
        executed = [l for l in log.split('\n') if l.startswith('# executed command:')
                    and '--horn-bmc-solver=smt-bw' in l]
        without = [l for l in executed
                   if not any(w.startswith('--horn-bw-check-bitblast=') for w in l.split())]
        if not executed or without:
            problems.append(f'lit {suite}: {len(without)} of {len(executed)} smt-bw '
                            'commands without --horn-bw-check-bitblast')
        other = [l for l in executed
                 if '/run-aiger/bin/' not in (l.split()[3] if len(l.split()) > 3 else '')]
        if other:
            problems.append(f'lit {suite}: {len(other)} smt-bw commands not from '
                            'run-aiger: ' + other[0][:160])
        # -- C6: two check lines for each RUN line that answers, none for
        # -- the others
        for k, ans in sorted(bw.items()):
            fname = k.replace('/', '_')
            text = read(os.path.join(bw_dir, 'check', fname))
            out = read(os.path.join(bw_dir, 'out', suite, f'{fname}.out'))
            if out is not None:
                errs = ENGINE_ERRORS.findall(out)
                if errs:
                    problems.append(f'lit {suite}: {k}: error about the bit-blasted '
                                    f'formula: {errs[0]}')
            if ans == 'none':
                per_suite[suite]['no answer'] += 1
                if text is not None:
                    problems.append(f'lit {suite}: {k} answers nothing but has a '
                                    'check file')
                continue
            per_suite[suite]['RUN lines'] += 1
            c, g = judge_pair(f'lit {suite}: {k}', check_lines(text), ans, problems, tally)
            if c:
                per_suite[suite][f'CNF-{c}'] += 1
            if c == 'UNKNOWN' or g == 'UNKNOWN':
                undecided.append(k)
    all_keys = set()
    for suite in ('opsem', 'opsem2'):
        all_keys |= {k.replace('/', '_') for k in
                     answers(os.path.join(bw_dir, f'answers-{suite}-smt-bw.txt'))}
    if os.path.isdir(os.path.join(bw_dir, 'check')):
        for f in sorted(set(os.listdir(os.path.join(bw_dir, 'check'))) - all_keys):
            problems.append(f'lit: check file {f} of no RUN line')
    op = per_suite['opsem']
    if op['CNF-OK'] == 0 or op['CNF-OK'] < 0.20 * op['RUN lines']:
        problems.append(f'lit opsem: CNF-OK on {op["CNF-OK"]} of {op["RUN lines"]} '
                        'RUN lines, under 20%')
    if per_suite['opsem2']['CNF-OK'] == 0:
        problems.append('lit opsem2: no CNF-OK')
    info.append(f'lit opsem: {dict(op)}; opsem2: {dict(per_suite["opsem2"])}')
    info.append('lit verdicts: ' + ', '.join(
        f'{k} {tally[k]}' for k in ('CNF-OK', 'CNF-BAD', 'CNF-UNKNOWN', 'NO-CNF',
                                    'AIG-OK', 'AIG-BAD', 'AIG-UNKNOWN', 'NO-AIG')))
    info.append(f'lit kinds: CNF exact {tally["CNF exact"]}, decided '
                f'{tally["CNF decided"]}')
    info.append('lit NO-CNF reasons: ' + ('; '.join(
        f'{k[8:]}: {v}' for k, v in sorted(tally.items()) if k.startswith('reason: '))
        or 'none'))
    info.append(f'lit undecided by Z3 in 60 s: {undecided or "none"}')
    info.append(f'lit sizes: at most {tally["vars"]} variables, {tally["clauses"]} '
                f'clauses; {tally["ms"]} ms in the writing checks in all')


# ---------------------------------------------------------------- hand


def hand_run(d, name):
    """(answer, rc, output, check-file text) of DIR/hand/NAME"""
    text = read(os.path.join(d, 'hand', f'{name}.log'))
    if text is None:
        return None
    ans = re.findall(r'^(sat|unsat|unknown)$', text, re.M)
    rc = re.findall(r'^rc (\d+)$', text, re.M)
    return (ans[-1] if ans else 'none', rc[-1] if rc else 'none', text,
            read(os.path.join(d, 'hand', f'{name}.check')))


def dimacs_header(path):
    """(V, C) of a DIMACS file's header and the number of clauses in it, or
    None"""
    text = read(path)
    if text is None:
        return None
    m = re.search(r'^p cnf (\d+) (\d+)\s*$', text, re.M)
    if not m:
        return (None, None, 0)
    n = sum(1 for l in text.split('\n')
            if l.strip() and not l.startswith(('c', 'p')) and l.split()[-1] == '0')
    return int(m.group(1)), int(m.group(2)), n


def check_hand(d, problems, info):
    h = os.path.join(d, 'hand')
    checked = []

    def expect(name, answer, said=(), check=None, files=(), no_files=(),
               exit_code='0'):
        """said: regexes each matching one line of the output; check: a
        list of regexes, the check file's lines in order (None: no check
        file); files and no_files: names under DIR/hand that must and must
        not exist. Also: no other line of the output about the bit-blasted
        formula, no engine error, and no temporary directory left"""
        r = hand_run(d, name)
        checked.append(name)
        if r is None:
            problems.append(f'hand {name}: no log')
            return None
        ans, rc, text, ctext = r
        if rc != exit_code:
            problems.append(f'hand {name}: exit {rc}, not {exit_code}')
        if ans != answer:
            problems.append(f'hand {name}: answers {ans}, not {answer}')
        about = [l for l in text.split('\n') if re.search(
            r'bit-blasted|no CNF|no AIGER|cannot write|cannot move|answers is wrong', l)]
        for rx in said:
            hit = [l for l in about if re.fullmatch(rx, l)]
            if len(hit) != 1:
                problems.append(f'hand {name}: {len(hit)} lines like {rx!r}')
        extra = [l for l in about if not any(re.fullmatch(rx, l) for rx in said)]
        for l in extra[:3]:
            problems.append(f'hand {name}: unexpected line: {l[:200]}')
        if check is None:
            if ctext is not None:
                problems.append(f'hand {name}: a check file: {ctext.strip()[:200]}')
        else:
            lines = check_lines(ctext)
            if len(lines) != len(check) or not all(
                    re.fullmatch(rx, l) for rx, l in zip(check, lines)):
                problems.append(f'hand {name}: check file {lines}, not {check}')
        for f in files:
            if not os.path.exists(os.path.join(h, f)):
                problems.append(f'hand {name}: no file {f}')
        for f in no_files:
            if os.path.exists(os.path.join(h, f)):
                problems.append(f'hand {name}: file {f} written')
        tmp = os.path.join(h, f'{name}.tmp')
        left = [f for f in (os.listdir(tmp) if os.path.isdir(tmp) else [])
                if f.startswith('sea-bitblast')]
        if left:
            problems.append(f'hand {name}: temporary directory left: {left[0]}')
        return r

    def sized(name, f, check_line):
        """the CNF file f has a header V C equal to the message's and to
        the check line's (if any), and C clauses"""
        r = hand_run(d, name)
        hd = dimacs_header(os.path.join(h, f))
        if r is None or hd is None:
            return
        m = re.search(r'^bit-blasted: CNF in \S+, (\d+) variables, (\d+) clauses', r[2],
                      re.M)
        v, c, n = hd
        if m is None or (v, c) != (int(m.group(1)), int(m.group(2))) or c != n:
            problems.append(f'hand {name}: {f} has header {v} {c} and {n} clauses; '
                            f'the message says {m.groups() if m else None}')
        if check_line:
            ml = re.match(r'CNF-OK (\d+) (\d+) ', check_lines(r[3])[check_line - 1]
                          if len(check_lines(r[3])) >= check_line else '')
            if not ml or (int(ml.group(1)), int(ml.group(2))) != (v, c):
                problems.append(f'hand {name}: check line sizes differ from {f}\'s')
        return hd

    def z3_says(f, answer):
        text = (read(os.path.join(h, f)) or '').strip()
        want = {'sat': 's SATISFIABLE', 'unsat': 's UNSATISFIABLE'}[answer]
        if text.split('\n')[0].strip() != want:
            problems.append(f'hand: z3 -dimacs on {f[:-3]}: {text[:80]!r}, not {want}')

    def aiger_read(f, letters, check_name):
        """the file starts with letters, the checker's reader read it, and its
        AND and output counts are the check line's"""
        p = os.path.join(h, f)
        with open(p, 'rb') if os.path.exists(p) else open(os.devnull, 'rb') as fh:
            head = fh.readline().decode('ascii', 'replace').split()
        if not head or head[0] != letters:
            problems.append(f'hand: {f} starts with {head[:1]}, not {letters}')
            return
        rd = (read(os.path.join(h, f + '.read')) or '').strip()
        m = re.fullmatch(r'read: (\d+) (\d+) (\d+) (\d+) (\d+)', rd)
        if not m:
            problems.append(f'hand: {f} not read back: {rd[:120]}')
            return
        r = hand_run(d, check_name)
        lines = check_lines(r[3]) if r else []
        ml = re.match(r'AIG-OK (\d+) (\d+) ', lines[1] if len(lines) > 1 else '')
        if not ml or (int(ml.group(1)), int(ml.group(2))) != (int(m.group(5)),
                                                              int(m.group(4))):
            problems.append(f'hand: {f} has {m.group(5)} ANDs and {m.group(4)} outputs; '
                            f'the check line says {lines[1:2]}')

    L = re.escape(h)
    num = r'\d+'
    cnf_msg = lambda f: (rf'bit-blasted: CNF in {L}/{re.escape(f)}, {num} variables, '
                         rf'{num} clauses \(the whole formula\)')
    aig_msg = lambda f: rf'bit-blasted: AIGER in {L}/{re.escape(f)} \(the whole formula\)'
    ok = lambda kind, a: rf'{kind}-OK {num} {num} exact {a} {num} ms'
    no = lambda kind, why: rf'NO-{kind} {num} ms {re.escape(why)}'
    warn = lambda what, why: rf'Warning: no {what}: {re.escape(why)}'

    # -- C3: the CNF written and checked; the installed Bitwuzla refuses AIGER
    expect('cnf-bw', 'unsat', [cnf_msg('cnf-bw.cnf'), warn('AIGER file', NO_AIGER)],
           [ok('CNF', 'unsat'), no('AIG', NO_AIGER)], ['cnf-bw.cnf'], ['cnf-bw.aag'])
    sized('cnf-bw', 'cnf-bw.cnf', 1)
    z3_says('cnf-bw.z3', 'unsat')
    expect('sat-bw', 'sat', [cnf_msg('sat-bw.cnf')],
           [ok('CNF', 'sat'), no('AIG', NO_AIGER)], ['sat-bw.cnf'])
    sized('sat-bw', 'sat-bw.cnf', 1)
    z3_says('sat-bw.z3', 'sat')
    # -- AIGER from run-aiger, read back here and checked by z3
    expect('aag', 'unsat', [cnf_msg('aag.cnf'), aig_msg('aag.aag')],
           [ok('CNF', 'unsat'), ok('AIG', 'unsat')], ['aag.cnf', 'aag.aag'])
    sized('aag', 'aag.cnf', 1)
    aiger_read('aag.aag', 'aag', 'aag')
    z3_says('aag.aag.z3', 'unsat')
    expect('aig', 'unsat', [aig_msg('aig.aig')],
           [ok('CNF', 'unsat'), ok('AIG', 'unsat')], ['aig.aig'])
    aiger_read('aig.aig', 'aig', 'aig')
    z3_says('aig.aig.z3', 'unsat')
    expect('aig-sat', 'sat', [aig_msg('aig-sat.aig')],
           [ok('CNF', 'sat'), ok('AIG', 'sat')], ['aig-sat.aig'])
    aiger_read('aig-sat.aig', 'aig', 'aig-sat')
    z3_says('aig-sat.aig.z3', 'sat')
    # -- C4: refused, each with its reason and no file
    only = 'only Bitwuzla bit-blasts (--horn-bmc-solver=smt-bw)'
    expect('smt-z3', 'unsat', [warn('CNF', only)], [no('CNF', only), no('AIG', only)],
           no_files=['smt-z3.cnf'])
    expect('z3', 'unsat', [warn('bit-blasted formula', only)],
           [no('CNF', only), no('AIG', only)], no_files=['z3.cnf'])
    stopped = 'Bitwuzla stopped before bit-blasting the formula (its check answered unknown)'
    expect('prop', 'unknown', [warn('CNF', stopped)],
           [no('CNF', stopped), no('AIG', stopped)], no_files=['prop.cnf'])
    decided = ('Bitwuzla decided the formula without bit-blasting it (while '
               'preprocessing, or by local search)')
    expect('prop-sat', 'sat', [warn('CNF', decided)],
           [no('CNF', decided), no('AIG', decided)], no_files=['prop-sat.cnf'])
    # -- a time limit: the exact formula kept, the array formula refused
    expect('hard', 'unknown', [cnf_msg('hard.cnf')], None, ['hard.cnf'])
    sized('hard', 'hard.cnf', 0)
    arrays = ('the formula has arrays, functions or quantifiers, so the file is only '
              'the last abstraction Bitwuzla solved, and its check answered unknown')
    expect('hard-mem', 'unknown', [warn('CNF', arrays)], None, no_files=['hard-mem.cnf'])
    # -- an unwritable path: an error, no crash; a compressed name refused
    expect('unwritable', 'unsat',
           [r'Error: cannot write /nonexistent-sea-dir/x\.cnf: .+'], None)
    expect('gz', 'unsat', [warn('AIGER file', 'compressed AIGER (.gz, .xz) is not '
                                'supported: name it .aag or .aig')], None,
           no_files=['gz.aag.gz', 'gz.aag', 'gz.aig'])
    # -- the check file is appended to; no option, nothing about it
    expect('append', 'unsat', [], ['earlier line', ok('CNF', 'unsat'), no('AIG', NO_AIGER)])
    expect('none', 'unsat', [], None)
    expect('notmp', 'unsat', [warn('CNF', 'cannot make a temporary directory: No such '
                                  'file or directory')], None, no_files=['notmp.cnf'])
    # -- after the review: the AIGER file named like the CNF, a check file
    # -- naming the CNF, a compressed CNF name
    same = "--horn-bw-write-aiger names the CNF's file"
    expect('same', 'unsat', [cnf_msg('same.cnf'), warn('AIGER file', same)],
           [ok('CNF', 'unsat'), no('AIG', same)], ['same.cnf'])
    sized('same', 'same.cnf', 1)
    expect('samelog', 'unsat',
           [r'Error: --horn-bw-check-bitblast names the file of --horn-bw-write-cnf '
            r'or --horn-bw-write-aiger: no bit-blasted formula written'], None,
           no_files=['samelog.cnf'])
    gz = 'compressed CNF (.gz, .xz) is not supported: Bitwuzla writes plain DIMACS'
    expect('gzcnf', 'unsat', [warn('CNF', gz)], [no('CNF', gz), no('AIG', NO_AIGER)],
           no_files=['gzcnf.cnf.gz', 'gzcnf.cnf'])
    # -- (survivors of the 3.5 bug run)
    expect('z3-aig', 'unsat', [warn('bit-blasted formula', only)], None,
           no_files=['z3-aig.aag'])
    expect('xz', 'unsat', [warn('AIGER file', 'compressed AIGER (.gz, .xz) is not '
                                'supported: name it .aag or .aig')], None,
           no_files=['xz.aig.xz', 'xz.aig'])
    expect('rewrite', 'unsat', [cnf_msg('rewrite.cnf')],
           ['earlier line', ok('CNF', 'unsat'), no('AIG', NO_AIGER)], ['rewrite.cnf'])
    sized('rewrite', 'rewrite.cnf', 2)
    expect('samelogaig', 'unsat',
           [r'Error: --horn-bw-check-bitblast names the file of --horn-bw-write-cnf '
            r'or --horn-bw-write-aiger: no bit-blasted formula written'], None,
           no_files=['samelogaig.aag'])
    nosolve = 'SeaHorn stops before solving'
    expect('nosolve', 'none', [warn('bit-blasted formula', nosolve)], None,
           no_files=['nosolve.cnf'])
    expect('nosolve-z3', 'none', [warn('bit-blasted formula', nosolve)], None,
           no_files=['nosolve-z3.cnf'])
    r = expect('sat-cex', 'sat', [cnf_msg('sat-cex.cnf')], None,
               ['sat-cex.cnf', 'sat-cex.ll'])
    if r:
        lines = r[2].split('\n')
        tr = [k for k, l in enumerate(lines) if l.startswith('Trace')]
        bb = [k for k, l in enumerate(lines) if l.startswith('bit-blasted: CNF in')]
        if not tr or not bb or bb[0] < tr[0]:
            problems.append('hand sat-cex: the bit-blasted formula is not written '
                            'after the counterexample')
    # -- the time limit: the whole formula has the 64-bit multiplier (at least
    # -- 64 * 64 variables for its partial products), not an abstraction
    hd = dimacs_header(os.path.join(h, 'hard.cnf'))
    if hd and (hd[0] or 0) < 64 * 64:
        problems.append(f'hand hard: {hd[0]} variables, fewer than a 64-bit '
                        'multiplier needs')
    # -- killed while writing: the temporary CNF was seen, and no file is left
    # -- (an empty directory may stay)
    checked.append('killed')
    kt = read(os.path.join(h, 'killed.log')) or ''
    if 'temporary CNF seen and seahorn sent SIGTERM: yes' not in kt:
        problems.append('hand killed: the temporary CNF was never seen, so the run '
                        'was not killed while writing it')
    if not re.search(r'^(sat|unsat|unknown)$', kt, re.M):
        problems.append('hand killed: no answer before the second check')
    if 'bit-blasted: CNF in' in kt:
        problems.append('hand killed: the second check finished, so it was not '
                        'killed in time')
    kd = os.path.join(h, 'killed.tmp')
    for sub in (os.listdir(kd) if os.path.isdir(kd) else []):
        p = os.path.join(kd, sub)
        left = os.listdir(p) if os.path.isdir(p) else [sub]
        if left:
            problems.append(f'hand killed: left in {sub}: {left[:3]}')
    if os.path.exists(os.path.join(h, 'killed.cnf')):
        problems.append('hand killed: killed.cnf written')
    info.append(f'hand: {len(checked)} runs checked')
    r = hand_run(d, 'cnf-bw')
    if r:
        info.append('hand cnf.c: ' + ' | '.join(check_lines(r[3])))


def judge(d, quick):
    problems, info = [], []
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


# ---------------------------------------------------------------- controls

DELETE = object()


def doctored(d, rel, old, new, count=1):
    """a copy of d with old replaced by new in rel (count times; 0: all).
    old may instead be a function from the text to the doctored text, or
    None to create rel with new as its text, or DELETE to remove rel. With
    rel None, old is a function that doctors the copy's directory (False:
    it could not)"""
    tmp = tempfile.mkdtemp(prefix='cnf-control-')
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


def write(path, text):
    with open(path, 'w') as f:
        f.write(text)


def drop_option(prefix):
    """the text with the first word starting with prefix removed from the
    first command lit executed that has one"""
    def f(text):
        lines = text.split('\n')
        for i, l in enumerate(lines):
            if l.startswith('# executed command:') and any(
                    w.startswith(prefix) for w in l.split()):
                lines[i] = ' '.join(w for w in l.split(' ') if not w.startswith(prefix))
                return '\n'.join(lines)
        return None
    return f


def one_less_passed(text):
    m = re.search(r'Passed\s*:\s*(\d+)', text)
    if not m:
        return None
    return text[:m.start(1)] + str(int(m.group(1)) - 1) + text[m.end(1):]


def keys_with(d, start, suite='opsem'):
    """the RUN lines of suite (TEST#k, / as _) whose check file starts with
    start"""
    out = []
    for k in sorted(answers(os.path.join(d, 'bw', f'answers-{suite}-smt-bw.txt'))):
        f = k.replace('/', '_')
        if (read(os.path.join(d, 'bw', 'check', f)) or '').startswith(start):
            out.append(f)
    return out


def edit_check(start, fn, every=False, suite='opsem'):
    """a control: the check file of the first (or every) RUN line of suite
    whose check file starts with start, changed by fn"""
    def f(d):
        keys = keys_with(d, start, suite)
        if not keys:
            return False
        for k in (keys if every else keys[:1]):
            p = os.path.join(d, 'bw', 'check', k)
            t = fn(read(p))
            if t is None:
                return False
            write(p, t)
        return True
    return f


def as_no_files(reason):
    return lambda t: f'NO-CNF 5 ms {reason}\nNO-AIG 5 ms {reason}\n'


def other_aig_reason(t):
    """the check lines with the NO-AIG line given another allowed reason
    than the NO-CNF line's"""
    a = ('Bitwuzla decided the formula without bit-blasting it (while '
         'preprocessing, or by local search)')
    b = 'Bitwuzla stopped before bit-blasting the formula (its check answered unknown)'
    m = re.search(r'^NO-AIG (\d+) ms (.*)$', t, re.M)
    if not m:
        return None
    return t[:m.start()] + f'NO-AIG {m.group(1)} ms ' + (b if m.group(2) == a else a) + \
        t[m.end():]


def with_engine_error(d):
    keys = keys_with(d, 'CNF-OK')
    if not keys:
        return False
    o = os.path.join(d, 'bw', 'out', 'opsem', keys[0] + '.out')
    if read(o) is None:
        return False
    write(o, read(o) + 'Error: the check writing the bit-blasted formula answered '
          'sat after unsat: one of the two answers is wrong\n')
    return True


def first_key(d, answer):
    bw = answers(os.path.join(d, 'bw', 'answers-opsem-smt-bw.txt'))
    for k in sorted(bw):
        if bw[k] == answer:
            return k.replace('/', '_')
    return 'none'


def no_answer_check(d):
    """a control: a check file for a RUN line that answers nothing (or, if
    every one answers, for a RUN line that does not exist)"""
    k = first_key(d, 'none')
    write(os.path.join(d, 'bw', 'check', k if k != 'none' else 'no-such-test#1'),
          'NO-CNF 0 ms x\nNO-AIG 0 ms x\n')
    return True


def make_tmp_left(name):
    def f(d):
        os.makedirs(os.path.join(d, 'hand', f'{name}.tmp', 'sea-bitblast-123456'),
                    exist_ok=True)
        return True
    return f


def cnf_line_first(t):
    """the log with its 'bit-blasted: CNF in' line moved to the top"""
    m = re.search(r'^bit-blasted: CNF in .*\n', t, re.M)
    return m.group(0) + t[:m.start()] + t[m.end():] if m else t


def hard_small(d):
    """hard.cnf and its message with 100 variables (an abstraction's size)"""
    for rel, rx, new in (('hand/hard.cnf', r'^p cnf \d+ ', 'p cnf 100 '),
                         ('hand/hard.log', r', \d+ variables,', ', 100 variables,')):
        p = os.path.join(d, rel)
        t = read(p)
        if t is None or not re.search(rx, t, re.M):
            return False
        write(p, re.sub(rx, new, t, count=1, flags=re.M))
    return True


def killed_left(d):
    """a bitblast.cnf left in the killed run's temporary directory"""
    p = os.path.join(d, 'hand', 'killed.tmp', 'sea-bitblast-123456')
    os.makedirs(p, exist_ok=True)
    write(os.path.join(p, 'bitblast.cnf'), 'p cnf 1 1\n')
    return True


def make_file(rel, text):
    def f(d):
        p = os.path.join(d, rel)
        if os.path.exists(p):
            return False
        write(p, text)
        return True
    return f


def main():
    if len(sys.argv) == 4 and sys.argv[1] == '--aiger':
        try:
            print('read: %d %d %d %d %d' % aiger_to_dimacs(sys.argv[2], sys.argv[3]))
        except (ValueError, OSError) as e:
            print(f'cannot read {sys.argv[2]}: {e}')
            sys.exit(1)
        return
    d = sys.argv[1]
    quick = os.environ.get('QUICK') == '1'
    problems, info = judge(d, quick)
    for line in info:
        print('CNF ' + line)
    for p in problems:
        print('PROBLEM ' + p)

    first = lambda rx, new: (lambda t: re.sub(rx, new, t, count=1, flags=re.M))
    controls = []
    if not quick:
        u, s = first_key(d, 'unsat'), first_key(d, 'sat')
        aig_ok = r'^AIG-OK (\d+ \d+ \w+ \w+ \d+ ms)$'
        controls += [
            ('a CNF Z3 disagrees with', None,
             edit_check('CNF-OK', first(r'^CNF-OK (.*)$', r'CNF-BAD \1: z3 says sat')), None),
            ('an AIGER file Z3 disagrees with', None,
             edit_check('CNF-OK', first(aig_ok, r'AIG-BAD \1: z3 says sat')), None),
            ('an AIGER file not read back', None,
             edit_check('CNF-OK', first(aig_ok, r'AIG-BAD \1: cannot read it: x')), None),
            ('a RUN line that answers without its check lines', f'bw/check/{u}',
             lambda t: '', None),
            ('a third check line', f'bw/check/{u}', lambda t: t + 'NO-CNF 0 ms x\n', None),
            ('the lines in the other order', f'bw/check/{u}',
             lambda t: '\n'.join(reversed(check_lines(t))) + '\n', None),
            ('a check file for a RUN line that answers nothing', None, no_answer_check,
             None),
            ('a check line with another answer than the run', None,
             edit_check('CNF-OK', first(r'^CNF-OK (\d+ \d+ \w+) (sat|unsat) ',
                                        lambda m: f'CNF-OK {m.group(1)} '
                                        f'{"unsat" if m.group(2) == "sat" else "sat"} ')),
             None),
            ('no CNF because only Bitwuzla bit-blasts', None,
             edit_check('CNF-OK', as_no_files(
                 'only Bitwuzla bit-blasts (--horn-bmc-solver=smt-bw)')), None),
            ('no CNF because two answers differ', None,
             edit_check('CNF-OK', as_no_files('its check answered sat, not unsat')), None),
            ('no AIGER file because of no AIGER support', None,
             edit_check('CNF-OK', first(aig_ok, 'NO-AIG 5 ms ' + NO_AIGER)), None),
            ('a NO-AIG reason other than the NO-CNF one', None,
             edit_check('NO-CNF', other_aig_reason), None),
            ('a CNF-OK line without its AIG-OK', None,
             edit_check('CNF-OK', first(aig_ok, r'AIG-UNKNOWN \1: z3 says unknown')), None),
            ('a check line not understood', f'bw/check/{u}',
             lambda t: re.sub(r'^(CNF|NO-CNF)', 'CNF-MAYBE', t, count=1), None),
            ('too few CNF-OK (every opsem one NO-CNF)', None,
             edit_check('CNF-OK', as_no_files(
                 'Bitwuzla stopped before bit-blasting the formula (its check answered '
                 'unknown)'), every=True), None),
            ('none in opsem2', None,
             edit_check('CNF-OK', as_no_files(
                 'Bitwuzla stopped before bit-blasting the formula (its check answered '
                 'unknown)'), every=True, suite='opsem2'), None),
            ('an answer changed by the check', 'bw/answers-opsem-smt-bw.txt',
             "ans=['unsat']", "ans=['unknown']", 1),
            ('an exit code changed by the check', 'bw/answers-opsem-smt-bw.txt',
             "rc=0 ans=['unsat']", "rc=-11 ans=['unsat']", 1),
            ('a RUN line not expanded with the check', 'bw/answers-opsem-smt-bw.txt',
             lambda t: t + 'CANNOT-EXPAND x line 1 :: y\n', None),
            ('other lit results', 'bw/lit.log', one_less_passed, None),
            ('a command without --horn-bw-check-bitblast', 'bw/opsem-smt-bw.log',
             drop_option('--horn-bw-check-bitblast='), None),
            ('a command not from run-aiger', 'bw/opsem-smt-bw.log',
             lambda t: t.replace('/run-aiger/bin/', '/run/bin/', 1), None),
            ('an engine error in an output', None, with_engine_error, None),
        ]
        if s == 'none':
            print('CNF note: no sat RUN line in opsem')
    controls += [
        ('cnf.c: Z3 disagrees with the CNF', 'hand/cnf-bw.check',
         first(r'^CNF-OK (.*)$', r'CNF-BAD \1: z3 says sat'), None),
        ('cnf.c: z3 -dimacs says sat', 'hand/cnf-bw.z3', lambda t: 's SATISFIABLE\n', None),
        ('cnf.c: the CNF not written', 'hand/cnf-bw.cnf', DELETE, None),
        ('cnf.c: the CNF\'s header wrong', 'hand/cnf-bw.cnf',
         first(r'^p cnf (\d+) (\d+)', lambda m: f'p cnf {m.group(1)} '
               f'{int(m.group(2)) + 1}'), None),
        ('cnf.c: the CNF\'s size not the message\'s', 'hand/cnf-bw.log',
         first(r'(\d+) clauses', lambda m: f'{int(m.group(1)) + 1} clauses'), None),
        ('cnf.c: an AIGER file from a Bitwuzla without AIGER', None,
         make_file('hand/cnf-bw.aag', 'aag 0 0 0 0 0\n'), None),
        ('cnf.c: no warning about AIGER', 'hand/cnf-bw.log',
         first(r'^Warning: no AIGER file: .*$', ''), None),
        ('cnf_sat.c: z3 -dimacs says unsat', 'hand/sat-bw.z3',
         lambda t: 's UNSATISFIABLE\n', None),
        ('cnf_sat.c: the check says unsat', 'hand/sat-bw.check',
         first(r' exact sat ', ' exact unsat '), None),
        ('aag: no AIGER file from run-aiger', 'hand/aag.check',
         first(r'^AIG-OK .*$', 'NO-AIG 5 ms ' + NO_AIGER), None),
        ('aag: the file binary', 'hand/aag.aag', first(r'^aag ', 'aig '), None),
        ('aag: not read back', 'hand/aag.aag.read', lambda t: 'cannot read it: x\n', None),
        ('aag: z3 says sat on it', 'hand/aag.aag.z3', lambda t: 's SATISFIABLE\n', None),
        ('aag: the AND count not the check line\'s', 'hand/aag.aag.read',
         first(r'(\d+)$', lambda m: str(int(m.group(1)) + 1)), None),
        ('aig: no message', 'hand/aig.log', first(r'^bit-blasted: AIGER.*$', ''), None),
        ('aig-sat: z3 says unsat on it', 'hand/aig-sat.aig.z3',
         lambda t: 's UNSATISFIABLE\n', None),
        ('smt-z3: a CNF written', None, make_file('hand/smt-z3.cnf', 'p cnf 1 1\n1 0\n'),
         None),
        ('the z3 engine: no check lines', 'hand/z3.check', DELETE, None),
        ('the z3 engine: no warning', 'hand/z3.log', first(r'^Warning: no bit-blasted.*$',
                                                         ''), None),
        ('local search: a CNF', 'hand/prop.check',
         first(r'^NO-CNF .*$', 'CNF-OK 10 10 exact unknown 0 ms'), None),
        ('local search sat: another reason', 'hand/prop-sat.log',
         first(r'decided the formula', 'did not decide the formula'), None),
        ('the time limit: no CNF', 'hand/hard.cnf', DELETE, None),
        ('the time limit: not the whole formula', 'hand/hard.log',
         first(r'\(the whole formula\)', '(the last abstraction Bitwuzla solved, which '
               'answered unknown)'), None),
        ('the array formula: a CNF', None, make_file('hand/hard-mem.cnf',
                                                     'p cnf 1 1\n1 0\n'), None),
        ('an unwritable path: no error', 'hand/unwritable.log',
         first(r'^Error: cannot write.*$', ''), None),
        ('an unwritable path: a crash', 'hand/unwritable.log',
         first(r'^rc 0$', 'rc 139'), None),
        ('a .gz name: a file', None, make_file('hand/gz.aag.gz', 'x'), None),
        ('the check file overwritten', 'hand/append.check', 'earlier line\n', ''),
        ('no option, but a message', 'hand/none.log',
         lambda t: t + 'bit-blasted: CNF in x, 1 variables, 1 clauses (the whole '
         'formula)\n', None),
        ('a temporary directory left', None, make_tmp_left('cnf-bw'), None),
        ('no temporary directory: a CNF', None, make_file('hand/notmp.cnf',
                                                       'p cnf 1 1\n1 0\n'), None),
        ('same: the AIGER file over the CNF', 'hand/same.cnf',
         lambda t: 'aag 0 0 0 0 0\n', None),
        ('same: no warning', 'hand/same.log', first(r'^Warning: no AIGER file.*$', ''),
         None),
        ('samelog: a CNF written', None, make_file('hand/samelog.cnf',
                                                  'p cnf 1 1\n1 0\n'), None),
        ('samelog: no error', 'hand/samelog.log',
         first(r'^Error: --horn-bw-check-bitblast.*$', ''), None),
        ('a .gz CNF name: a file', None, make_file('hand/gzcnf.cnf.gz',
                                                  'p cnf 1 1\n1 0\n'), None),
        ('killed: a temporary file left', None, killed_left, None),
        ('z3-aig: an AIGER file', None, make_file('hand/z3-aig.aag', 'aag 0 0 0 0 0\n'),
         None),
        ('xz: no warning', 'hand/xz.log', first(r'^Warning: no AIGER file.*$', ''), None),
        ('rewrite: the old CNF kept', 'hand/rewrite.cnf', lambda t: 'old\n', None),
        ('rewrite: the check file overwritten', 'hand/rewrite.check', 'earlier line\n',
         ''),
        ('samelogaig: an AIGER file', None, make_file('hand/samelogaig.aag',
                                                      'aag 0 0 0 0 0\n'), None),
        ('nosolve: no warning', 'hand/nosolve.log',
         first(r'^Warning: no bit-blasted.*$', ''), None),
        ('nosolve-z3: a CNF', None, make_file('hand/nosolve-z3.cnf', 'p cnf 1 1\n1 0\n'),
         None),
        ('sat-cex: the CNF before the trace', 'hand/sat-cex.log', cnf_line_first, None),
        ('hard: the abstraction only', None, hard_small, None),
        ('killed: no answer', 'hand/killed.log', first(r'^unknown$', ''), None),
        ('killed: never killed', 'hand/killed.log', first(r'SIGTERM: yes', 'SIGTERM: no'),
         None),
        ('killed: the second check finished', 'hand/killed.log',
         lambda t: t + 'bit-blasted: CNF in x, 1 variables, 1 clauses (the whole '
         'formula)\n', None),
        ('an engine error in a hand run', 'hand/aag.log', lambda t: t +
         'Error: the check writing the bit-blasted formula answered sat after unsat: '
         'one of the two answers is wrong\n', None),
        ('the memory guard killed a seahorn', 'memguard.log', lambda t:
         t + 'KILLED 1 3100 MB (per-process) seahorn x.ll\n', None),
        ('the memory guard did not run', 'memguard.log', DELETE, None),
    ]
    base = set(problems)
    caught = 0
    for c in controls:
        name, rel, old, new = c[:4]
        made = doctored(d, rel, old, new, c[4] if len(c) > 4 else 0)
        if made is None:
            print(f'CNF control {name}: could not be made in {rel}: FAILED')
            continue
        tmp, dst = made
        p, _ = judge(dst, quick)
        shutil.rmtree(tmp)
        if set(p) - base:
            caught += 1
            print(f'CNF control {name}: FAILED (good)')
        else:
            print(f'CNF control {name}: passed (BAD)')
    print(f'CNF controls: {caught}/{len(controls)} failed as they should')
    ok = not problems and caught == len(controls)
    print('CNF PASS' if ok else 'CNF FAIL')
    sys.exit(0 if ok else 1)


main()
