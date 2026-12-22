#!/usr/bin/env python3
"""Exhaustive, solver-independent oracle for incremental BMC on mixed-semantics IR.

Run with the memory guard active. The output directory must be new. Example:
  python3 -I scratch/check_inc_bounds.py "$HOME/builds/seahorn/results/bounds-1"
"""
import argparse
import itertools
import os
from pathlib import Path
import random
import re
import subprocess
import sys
from collections import Counter


def systems(seed):
    """Construct cases with first failure at 1, in the middle, at K, or later."""
    rng = random.Random(seed)
    for n in range(8):
        cap = rng.randrange(4, 8)
        # Keep enough as-yet-unseen values for a failure exactly at cap.
        for _ in range(100):
            mul, xor, delta = rng.randrange(3, 128, 2), rng.randrange(256), rng.randrange(1, 64)
            reach = [set(), set(range(4))]
            for i in range(1, cap):
                reach.append({((((x * mul + i) & 255) ^ xor) + d) & 255
                              for x in reach[i] for d in (delta, -delta)})
            first = {}
            for i, values in enumerate(reach):
                for v in sorted(values):
                    first.setdefault(v, i)
            never = set(range(256)) - first.keys()
            if never and set(first.values()) == set(range(1, cap + 1)):
                break
        else:
            raise RuntimeError('could not obtain diverse first visits')

        def target(i):
            return next(v for v in sorted(first) if first[v] == i)

        safe = min(never)
        for label, k, value in [('first', 1, target(1)), ('middle', cap, target(cap // 2)),
                                ('exact', cap, target(cap)), ('later', cap - 1, target(cap)),
                                ('bounded', 1, safe), ('complete', cap, safe),
                                ('early', cap + 3, safe)]:
            # H can be reached exactly cap times. The chain can prove it
            # cannot continue at cap+1, but cannot check an exit beyond K.
            found = first.get(value, cap + 1)
            answer = 'sat' if found <= min(cap, k) else 'unsat'
            last = min(k, found)
            kind = 'complete' if answer == 'unsat' and k >= cap else 'bounded'
            expected = ['sat' if value in states else 'unsat' for states in reach[:last+1]]
            if last > cap:
                expected.append('unsat')
            ir = f'''target datalayout = "e-m:o-i64:64-i128:128-n32:64-S128"
target triple = "arm64-apple-macosx16.0.0"
declare i8 @nd_input()
declare i1 @nd_continue()
declare i1 @nd_sign()
declare void @verifier.assume(i1)
declare void @seahorn.fail()
define i32 @main() {{
entry:
  %raw = call i8 @nd_input()
  %start = and i8 %raw, 3
  br label %head
head:
  %i = phi i8 [1, %entry], [%inc, %step]
  %x = phi i8 [%start, %entry], [%next, %step]
  %go = call i1 @nd_continue()
  %room = icmp ult i8 %i, {cap}
  %more = and i1 %room, %go
  br i1 %more, label %step, label %exit
step:
  %p = mul i8 %x, {mul}
  %q = add i8 %p, %i
  %r = xor i8 %q, {xor}
  %sign = call i1 @nd_sign()
  %d = select i1 %sign, i8 {delta}, i8 -{delta}
  %next = add i8 %r, %d
  %inc = add i8 %i, 1
  br label %head
exit:
  %bad = icmp eq i8 %x, {value}
  call void @verifier.assume(i1 %bad)
  call void @seahorn.fail()
  br label %return
return:
  ret i32 0
}}
'''
            yield f'{n}-{label}', ir, k, expected, (answer, str(last), kind)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--seed', type=int, default=3802)
    parser.add_argument('--build', default='build')
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    builds = Path(os.environ.get('SEAHORN_BUILDS', Path.home() / 'builds/seahorn'))
    binary = builds / args.build / 'run/bin/seahorn'
    results, errors, totals = [], [], Counter()
    for name, ir, k, expected, end in systems(args.seed):
        src = out / (name + '.ll')
        src.write_text(ir)
        for solver, mode in itertools.product(('smt-bw', 'smt-z3'), ('push', 'assume')):
            key = f'{name}-{solver}-{mode}'
            check = out / (key + '.check')
            cmd = [str(binary), '--horn-bmc', '--horn-bv2', '--horn-solve',
                   '--horn-bmc-solver=' + solver, '--horn-bmc-inc-mode=' + mode,
                   '--horn-bmc-inc-bound=' + str(k), '--horn-bmc-inc-check=' + str(check),
                   '--horn-bmc-solver-timeout=5', str(src)]
            p = subprocess.run(cmd, cwd=out, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, timeout=60)
            (out / (key + '.log')).write_text(p.stdout)
            lines = check.read_text().splitlines() if check.exists() else []
            ok = (p.returncode == 0 and len(lines) == len(expected) + 1
                  and lines[-1].split() == ['INC-END', *end]
                  and re.findall(r'^(sat|unsat|unknown)$', p.stdout, re.M) == [end[0]])
            for i, a in enumerate(expected):
                if i >= len(lines) or not re.fullmatch(fr'INC {i} {a} {a} \d+ \d+', lines[i]):
                    ok = False
            if not ok:
                errors.append(key)
            totals['checks'] += len(expected)
            totals[end[0] if end[0] == 'sat' else end[2]] += 1
            results.append('\t'.join((key, str(k), *end, 'PASS' if ok else 'FAIL')))
    (out / 'results.tsv').write_text('case\tK\texpected\tlast\tkind\tresult\n' +
                                     '\n'.join(results) + '\n')
    print(f'Seed {args.seed}, {len(results)} solver/mode runs, {dict(totals)}, {len(errors)} failures')
    if errors:
        print('Failed:', ', '.join(errors[:15]))
    return int(bool(errors) or not all(totals[x] for x in ('sat', 'complete', 'bounded')))


if __name__ == '__main__':
    sys.exit(main())
