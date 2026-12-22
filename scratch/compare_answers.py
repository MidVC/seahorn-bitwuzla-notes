#!/usr/bin/env python3
# Compare the answers of two solvers test by test, from two outputs of
# rerun_lit_tests.py (run with STATUS-REGEX 'PASS|FAIL|XFAIL|XPASS').
# A test is SAME (both give the same answer), BW-UNKNOWN (the second solver
# answers unknown where the first answers sat or unsat), NO-ANSWER (neither
# prints sat, unsat or unknown, and both exit the same way), or DIFFERENT
# (any other mismatch: a wrong answer, a crash or a missing answer), or
# Z3-UNKNOWN (the first answers unknown where the second answers, as the
# test's CHECK lines expect; otherwise it is DIFFERENT).
# Since plan 1.7 the entries are RUN lines, TEST#k. The last two lines give
# the counts for every RUN line, then for the first RUN lines only (what
# earlier steps counted, one per test).
# Usage: python3 -I scratch/compare_answers.py Z3-ANSWERS BW-ANSWERS
import collections, re, sys


def answers(path):
    out = {}
    for line in open(path):
        m = re.match(r'\S+\s+rc=(\S+) ans=(\[.*?\]) expect=(\[.*?\]) (\S+) ::', line)
        if m:
            ans = re.findall(r"'(\w+)'", m.group(2))
            out[m.group(4)] = (ans[-1] if ans else 'none', m.group(1),
                               re.findall(r"'(\w+)'", m.group(3)))
    return out


z3, bw = answers(sys.argv[1]), answers(sys.argv[2])
counts, first = collections.Counter(), collections.Counter()
for name in sorted(set(z3) | set(bw)):
    (za, zrc, _), (ba, brc, expect) = (z3.get(name, ('missing', '-', [])),
                                       bw.get(name, ('missing', '-', [])))
    if za == ba == 'none':
        verdict = 'NO-ANSWER' if zrc == brc else 'DIFFERENT'
    elif za == ba:
        verdict = 'SAME'
    elif ba == 'unknown' and za in ('sat', 'unsat'):
        verdict = 'BW-UNKNOWN'
    elif za == 'unknown' and ba in ('sat', 'unsat'):
        # -- Z3 is incomplete with lambdas (plan 1.7); not a disagreement,
        # -- unless the answer is not the one the test expects
        verdict = 'DIFFERENT' if expect and ba not in expect else 'Z3-UNKNOWN'
    else:
        verdict = 'DIFFERENT'
    counts[verdict] += 1
    if name.endswith('#1'):
        first[verdict] += 1
    if verdict != 'SAME':
        print(f'{verdict:10} {name:50} z3={za} (rc {zrc})  bw={ba} (rc {brc})')
print('all RUN lines:', dict(counts))
print('first RUN lines:', dict(first))
