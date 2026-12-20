#!/usr/bin/env python3
"""Offline test of the Devanagari/0-9 date formulas in workflow/deep-read.json (no credits, standard library only).

A small re-implementation of the Playground Check-block formula language, limited to what these formulas use: the same
tokens, the same precedence (* / before + - before comparisons) and mid / len / in / if / floor with the Playground's
rules (any value that is not a number makes the result empty, so the rule goes to a person). The real Playground run of
D02 is in runs/raw/deep_fix_D02.json.
"""
import datetime
import json
import math
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOK = re.compile(r'\s*(?:(\d+(?:\.\d+)?)|("[^"]*"|\'[^\']*\')|([A-Za-z_@][A-Za-z0-9_@]*(?:\.[A-Za-z0-9_]+|\[[^\]]*\])*)|(<=|>=|==|!=|&&|\|\||[-+*/(),<>!]))')
ASCII = re.compile(r'[0-9]')
def num(v):
    if v is None or isinstance(v, bool): return None
    if isinstance(v, (int, float)): return v
    s = str(v).strip()
    return float(s) if re.fullmatch(r'-?[0-9]+(\.[0-9]+)?', s) else None
def eq(a, b):
    x, y = num(a), num(b)
    if x is not None and y is not None: return abs(x - y) < .005
    return str(a).strip().lower() == str(b).strip().lower()
def truthy(v): return v is True or (isinstance(v, (int, float)) and not isinstance(v, bool) and v != 0) or (isinstance(v, str) and v.strip().lower() in ('true', 'yes'))
_TOKS = {}


def tokens(expr):
    if expr not in _TOKS:
        toks, pos = [], 0
        while pos < len(expr) and expr[pos:].strip():
            m = TOK.match(expr, pos); assert m, expr[pos:pos+20]
            toks.append(next(g for g in m.groups() if g is not None)); pos = m.end()
        _TOKS[expr] = toks
    return _TOKS[expr]


def ev(expr, facts):
    toks = tokens(expr)
    i = [0]
    peek = lambda: toks[i[0]] if i[0] < len(toks) else None
    def take(t=None):
        o = toks[i[0]]; i[0] += 1
        assert t is None or o == t, (t, o); return o
    def arith(a, b, op):
        a, b = num(a), num(b)
        if a is None or b is None: return None
        return a + b if op == '+' else a - b if op == '-' else a * b if op == '*' else (None if b == 0 else a / b)
    def fn(name, a):
        n = name.lower()
        if n == 'mid':
            if a[0] is None: return None
            s = re.sub(r'\s+', '', str(a[0])); st = max(1, int(num(a[1]) or 1))
            return s[st - 1: st - 1 + int(num(a[2]))]
        if n == 'in':
            if a[0] is None or (isinstance(a[0], str) and not a[0].strip()): return None
            return any(eq(a[0], r) for r in a[1:])
        if n == 'if': return None if a[0] is None else (a[1] if truthy(a[0]) else a[2])
        if n == 'len': return None if a[0] is None else len(re.sub(r'\s+', '', str(a[0])))
        if n == 'floor': return None if num(a[0]) is None else math.floor(num(a[0]))
        raise ValueError(n)
    def atom():
        t = take()
        if t == '(':
            v = orx(); take(')'); return v
        if t == '-': return arith(0, atom(), '-')
        if re.match(r'\d', t): return float(t)
        if t[0] in '"\'': return t[1:-1]
        if peek() == '(':
            take('('); a = []
            if peek() != ')':
                a.append(orx())
                while peek() == ',': take(','); a.append(orx())
            take(')'); return fn(t, a)
        blk, key = t.split('.', 1); v = facts.get(blk, {}).get(key); return None if v in (None, '') else v
    def mul():
        v = atom()
        while peek() in ('*', '/'): op = take(); v = arith(v, atom(), op)
        return v
    def add():
        v = mul()
        while peek() in ('+', '-'): op = take(); v = arith(v, mul(), op)
        return v
    def cmp():
        v = add()
        while peek() in ('<', '<=', '>', '>=', '==', '!='):
            op = take(); w = add()
            if v is None or w is None: v = None; continue
            if op in ('==', '!='): r = eq(v, w); v = r if op == '==' else not r; continue
            a, b = num(v), num(w)
            v = None if a is None or b is None else {'<': a < b, '<=': a <= b, '>': a > b, '>=': a >= b}[op]
        return v
    orx = cmp
    v = orx(); assert i[0] == len(toks); return v
def convert(printed, rules):
    facts = {"e1": {"date_of_death_as_printed": printed}, "c1": {}}
    for r in rules:
        v = ev(r["calc"], facts)
        facts["c1"][r["key"]] = None if v is None else round(v, 6)
    return facts["c1"]


def main():
    wf = json.load(open(os.path.join(ROOT, "workflow", "deep-read.json"), encoding="utf-8"))
    rules = [r for b in wf["blocks"] if b["type"] == "check" for r in b["rules"] if r.get("calc") and r.get("key")]
    epoch, dev = datetime.date(1970, 1, 1), str.maketrans("0123456789", "\u0966\u0967\u0968\u0969\u096a\u096b\u096c\u096d\u096e\u096f")
    # every 97th day from 1950 to 2099, in 0-9 and in Devanagari digits, with - / . separators
    n = bad = 0
    d = datetime.date(1950, 1, 1)
    while d.year < 2100:
        for sep in "-/.":
            s = d.strftime(f"%d{sep}%m{sep}%Y")
            for v in (s, s.translate(dev)):
                n += 1
                bad += convert(v, rules)["death_date"] != (d - epoch).days
        d += datetime.timedelta(days=97)
    # inputs that must give no value (so the claim goes to a person instead of a guessed date)
    refuse = ["", "2-11-2026", "02112026", "02-11-20261", "O2-11-2026", "\u0966\u0968-\u0967\u0967-\u0968\u0966\u0968", "02 Nov 2026"]
    wrong = [v for v in refuse if convert(v, rules)["death_date"] is not None]
    d02 = convert("\u0966\u0968-\u0967\u0967-\u0968\u0966\u0968\u096c", rules)
    print(f"{n} dates converted, {bad} wrong; {len(refuse) - len(wrong)}/{len(refuse)} malformed inputs refused {wrong or ''}")
    print("D02 as printed -> day/month/year", d02["death_day"], d02["death_month"], d02["death_year"],
          "->", epoch + datetime.timedelta(days=d02["death_date"]))
    raise SystemExit(1 if bad or wrong else 0)


if __name__ == "__main__":
    main()
