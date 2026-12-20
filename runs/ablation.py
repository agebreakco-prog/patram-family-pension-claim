#!/usr/bin/env python3
"""Ablation study, computed offline from the unedited Playground results in runs/raw/ (no new model calls).

Each claim was read once by Patram (4 Extract steps). Here we keep those exact reads and re-run the
decision with parts of the rule set removed or replaced, to show which part of the workflow earns which
catch. The decision logic is the Playground's: any failed rule of severity "fail" -> RETURN, else any
failed or empty rule of severity "flag" -> REVIEW, else APPROVE. The script first checks that this logic
reproduces every recorded Playground decision, then writes ablation.md.
"""
import csv, glob, json, math, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEV = {}
for b in json.load(open(os.path.join(ROOT, "workflow", "family-pension.json")))["blocks"]:
    for r in b.get("rules") or []:
        SEV[r["id"]] = r["severity"]
MAP = {"approve": "APPROVE", "reject": "RETURN", "refer": "REVIEW"}

expected = {}
for f in ("cases.csv", "stress_cases.csv"):
    for c in csv.DictReader(open(os.path.join(ROOT, "tests", f))):
        expected[c["case_id"]] = (c["expected_outcome"], c["mutation"])

runs = {}
for p in sorted(glob.glob(os.path.join(ROOT, "runs", "raw", "full_*.json")) + glob.glob(os.path.join(ROOT, "runs", "raw", "stress_*.json"))):
    for r in json.load(open(p)):
        if r["status"] == "done":
            runs[re.match(r"([CS]\d\d)", r["file"]).group(1)] = r


def decide(statuses):
    """statuses: list of (status, severity) for failed rules only."""
    if any(s == "fail" for s, _ in statuses):
        return "RETURN"
    if statuses:
        return "REVIEW"
    return "APPROVE"


def failed(r, drop=()):
    return [(x["status"], SEV[x["id"]]) for x in r["decision"]["rules"] if x["status"] != "pass" and x["id"] not in drop]


# 1. the reimplemented logic must reproduce every recorded decision
for cid, r in runs.items():
    assert decide(failed(r)) == MAP[r["decision"]["outcome"]["status"]], cid


def norm(v):
    return re.sub(r"\s+", " ", str(v or "")).strip().lower()


def exact_names(r):
    """Replace the four fuzzy name rules by exact string equality on the same Patram reads."""
    f = r["facts"]
    pairs = {"r13": ("e2", "deceased_name", "e3", "pensioner_name"), "r14": ("e1", "pensioner_name", "e3", "pensioner_name"),
             "r16": ("e1", "claimant_name", "e3", "nominee_name"), "r18": ("e1", "claimant_name", "e4", "account_holder")}
    out = [(x["status"], SEV[x["id"]]) for x in r["decision"]["rules"] if x["status"] != "pass" and x["id"] not in pairs]
    for rid, (a, fa, b, fb) in pairs.items():
        va, vb = (f.get(a) or {}).get(fa), (f.get(b) or {}).get(fb)
        if not va or not vb:
            out.append(("flag", SEV[rid]))
        elif norm(va) != norm(vb):
            out.append(("fail" if SEV[rid] == "fail" else "flag", SEV[rid]))
    return out


def baseline_rules_on_good_reads(r):
    """The baseline's 6 exact-match rules (all severity fail), but fed with the full workflow's per-document reads."""
    f = r["facts"]; g = lambda d, k: (f.get(d) or {}).get(k)
    pairs = [(g("e2", "deceased_name"), g("e3", "pensioner_name")), (g("e1", "ppo_number"), g("e3", "ppo_number")),
             (g("e1", "claimant_name"), g("e3", "nominee_name")), (g("e1", "account_number"), g("e4", "account_number")),
             (g("e1", "ifsc"), g("e4", "ifsc")), (g("e1", "date_of_death"), g("e2", "date_of_death"))]
    return [("fail", "fail") for a, b in pairs if norm(a) != norm(b)]


DOC = [f"r0{i}" for i in range(1, 9)]
LEG = ["r09", "r10", "r11", "r12"]
DATE = ["r23", "r24"]
VARIANTS = [
    ("Full workflow (as submitted)", lambda r: failed(r)),
    ("No document-type rules (r01-r08)", lambda r: failed(r, DOC)),
    ("No legibility rules (r09-r12)", lambda r: failed(r, LEG)),
    ("No date logic (death after retirement, not in future)", lambda r: failed(r, DATE)),
    ("Exact name match instead of fuzzy", exact_names),
    ("Same 4 Patram reads + baseline's 6 exact rules", baseline_rules_on_good_reads),
]


def wilson(k, n, z=1.96):
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0, c - h), min(1, c + h)


ids = sorted(runs)
main = [c for c in ids if c.startswith("C")]
L = ["# Ablation: which part of the workflow earns which catch\n",
     "Computed offline by `runs/ablation.py` from the unedited Playground results in `runs/raw/` (no new model calls). "
     "Patram's reads are kept exactly as recorded; only the decision rules change. The script first verifies that its decision logic "
     f"reproduces all {len(ids)} recorded Playground decisions.\n",
     "| Variant | Main 19 correct | All 25 correct | Problem claims wrongly approved | Clean claims held up | Cases that change |",
     "|---|---|---|---|---|---|"]
for name, fn in VARIANTS:
    dec = {c: decide(fn(runs[c])) for c in ids}
    ok = lambda cs: sum(dec[c] == expected[c][0] for c in cs)
    bad_appr = sum(1 for c in ids if expected[c][0] != "APPROVE" and dec[c] == "APPROVE")
    n_prob = sum(1 for c in ids if expected[c][0] != "APPROVE")
    held = sum(1 for c in ids if expected[c][0] == "APPROVE" and dec[c] != "APPROVE")
    n_clean = len(ids) - n_prob
    full = {c: decide(failed(runs[c])) for c in ids}
    changed = [f"{c} {expected[c][1]} -> {dec[c]}" for c in ids if dec[c] != full[c]]
    L.append(f"| {name} | {ok(main)}/{len(main)} | {ok(ids)}/{len(ids)} | {bad_appr}/{n_prob} | {held}/{n_clean} | {'; '.join(changed) or '-'} |")
k = sum(decide(failed(runs[c])) == expected[c][0] for c in main)
lo, hi = wilson(k, len(main))
L.append("")
L.append(f"**Uncertainty.** {k}/{len(main)} on the main set has a 95% Wilson interval of {lo*100:.0f}-{hi*100:.0f}%; "
         f"with 25 claims these numbers show the design works on the planted problems, not a production error rate.")
open(os.path.join(ROOT, "ablation.md"), "w").write("\n".join(L) + "\n")
print("\n".join(L))
