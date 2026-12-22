#!/usr/bin/env python3
"""Compare two lit JUnit XML results test by test.

Usage: python3 scratch/compare_lit_xml.py BASE.xml NEW.xml
Prints the totals of each file and every test whose status differs.
"""
import sys
import xml.etree.ElementTree as ET


def statuses(path):
    res = {}
    for tc in ET.parse(path).getroot().iter("testcase"):
        if tc.find("failure") is not None:
            st = "FAIL"
        elif tc.find("skipped") is not None:
            st = "SKIP"
        else:
            st = "PASS"
        res[tc.get("name")] = st
    return res


def totals(res):
    out = {}
    for st in res.values():
        out[st] = out.get(st, 0) + 1
    return " ".join(f"{k}={v}" for k, v in sorted(out.items()))


base, new = statuses(sys.argv[1]), statuses(sys.argv[2])
print("base:", totals(base))
print("new: ", totals(new))
for name in sorted(set(base) | set(new)):
    b, n = base.get(name, "-"), new.get(name, "-")
    if b != n:
        print(f"  {name}: {b} -> {n}")
