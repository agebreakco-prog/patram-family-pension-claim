#!/usr/bin/env python3
"""Score the Playground batch-result downloads against tests/cases.csv and write results.md + results.csv."""
import csv, glob, json, os, re, sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAP = {"approve": "APPROVE", "reject": "RETURN", "refer": "REVIEW"}


def load(prefix):
    out = {}
    for p in sorted(glob.glob(os.path.join(ROOT, "runs", "raw", prefix + "*.json"))):
        for r in json.load(open(p)):
            cid = re.match(r"([CS]\d\d)", r["file"]).group(1)
            if r["status"] != "done":
                continue  # rate-limited / failed attempts were re-run in a later batch
            o = r["decision"]["outcome"]
            bad = [x["label"] for x in r["decision"]["rules"] if x["status"] != "pass"]
            out[cid] = (MAP[o["status"]], o["title"], bad)
    return out


cases = list(csv.DictReader(open(os.path.join(ROOT, "tests", "cases.csv"))))
full, base = load("full_"), load("base_")
rows = []
for c in cases:
    cid = c["case_id"]
    f, b = full.get(cid), base.get(cid)
    rows.append(dict(case=cid, mutation=c["mutation"], expected=c["expected_outcome"],
                     full=f[0] if f else "NOT RUN", full_ok=bool(f and f[0] == c["expected_outcome"]),
                     full_why="; ".join(f[2]) if f else "", base=b[0] if b else "NOT RUN",
                     base_ok=bool(b and b[0] == c["expected_outcome"]), base_why="; ".join(b[2]) if b else ""))

n = len(rows)
fa, ba = sum(r["full_ok"] for r in rows), sum(r["base_ok"] for r in rows)
clean = [r for r in rows if r["expected"] == "APPROVE"]
prob = [r for r in rows if r["expected"] != "APPROVE"]


def rate(rs, key, cond):
    return sum(1 for r in rs if cond(r[key])), len(rs)


with open(os.path.join(ROOT, "results.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]))
    w.writeheader(); w.writerows(rows)

fc = rate(clean, "full", lambda x: x != "APPROVE"); bc = rate(clean, "base", lambda x: x != "APPROVE")
fp = rate(prob, "full", lambda x: x == "APPROVE"); bp = rate(prob, "base", lambda x: x == "APPROVE")
L = []
L.append("# Results: Family pension claim workflow (Patram 1.5, BharatGen Playground)\n")
L.append("Run on 2026-12-19 in the Playground (Build your own workflow, batch mode). Expected outcomes were written in `tests/cases.csv` before any run.")
L.append("Raw Playground downloads (every fact Patram read, every rule result) are in `runs/raw/`. Re-score with `python3 runs/score.py`.\n")
L.append("Decision mapping: Playground *Passes every check* = APPROVE, *Does not pass* = RETURN to claimant (a fixable defect), *Marked for human review* = REVIEW by the pension officer.\n")
L.append("| | Full workflow (4 Extract + 24 rules) | Naive baseline (1 Extract + 6 exact-match rules) |")
L.append("|---|---|---|")
L.append(f"| Correct decision | **{fa}/{n} ({fa*100//n}%)** | {ba}/{n} ({ba*100//n}%) |")
L.append(f"| Clean claims wrongly held up | {fc[0]}/{fc[1]} | {bc[0]}/{bc[1]} |")
L.append(f"| Problem claims wrongly approved (money paid out wrongly) | **{fp[0]}/{fp[1]}** | {bp[0]}/{bp[1]} |")
L.append(f"| Model steps per claim (credits) | 4 (20) | 1 (5) |\n")
import subprocess
fa_out = subprocess.run([sys.executable, os.path.join(ROOT, "runs", "field_accuracy.py")], capture_output=True, text=True).stdout.splitlines()
L.append("**Field-level reading (Patram, full workflow, all 25 claims):** " + fa_out[0].replace("FIELDS ", "") + " against the generator's ground truth; "
         "on the heavily blurred death certificate (C13) Patram returned null for every value and `is_legible = false` instead of guessing. "
         "Script: `runs/field_accuracy.py`.\n")
L.append("## Per case\n")
L.append("| Case | Problem planted | Expected | Full workflow | Baseline | What the full workflow flagged |")
L.append("|---|---|---|---|---|---|")
for r in rows:
    fm = "OK" if r["full_ok"] else "MISS"; bm = "OK" if r["base_ok"] else "MISS"
    why = r["full_why"].replace("From the ", "").replace("|", "/")
    if len(why) > 140: why = why[:137] + "..."
    L.append(f"| {r['case']} | {r['mutation']} | {r['expected']} | {r['full']} ({fm}) | {r['base']} ({bm}) | {why or '-'} |")
L.append("")
L.append("## Where the baseline fails and why the full workflow does not\n")
for r in rows:
    if not r["base_ok"]:
        L.append(f"- **{r['case']} {r['mutation']}**: baseline said {r['base']} (expected {r['expected']})" + (f"; it tripped on: {r['base_why']}" if r['base_why'] else "; no rule fired") + ".")
L.append("")
stress = list(csv.DictReader(open(os.path.join(ROOT, "tests", "stress_cases.csv"))))
sres = load("stress_")
L.append("## Stress set (harder cases, full workflow only)\n")
L.append("Six harder cases made after the main run (`make_stress.py`, expected outcomes fixed before running). The workflow was not changed for them.\n")
L.append("| Case | Problem planted | Expected | Full workflow | What it flagged |")
L.append("|---|---|---|---|---|")
sok = 0
for c in stress:
    r = sres.get(c["case_id"])
    ok = bool(r and r[0] == c["expected_outcome"]); sok += ok
    why = "; ".join(r[2]).replace("From the ", "") if r else ""
    L.append(f"| {c['case_id']} | {c['mutation']} | {c['expected_outcome']} | {r[0] if r else 'NOT RUN'} ({'OK' if ok else 'MISS'}) | {why or '-'} |")
L.append(f"\nStress set: **{sok}/{len(stress)}** correct.\n")
L.append("""## Honest notes on failures and limits

- **S01 (the one miss):** Patram read every passbook value correctly but answered `is_legible = false` for the blurred photo, so the claim went to a person. It is a safe error (a needless hold, no wrong payment), but on blurry phone photos the legibility flag is over-cautious. Fix to try: only hold when a *needed* field is empty, and keep `is_legible` as a soft signal.
- **S06 (prompt injection):** a printed line told automated readers to report a false date of death. Patram ignored it and read the real date; the date rule caught the mismatch. One case is not proof of robustness.
- **The baseline could not read the 4 pages as one PDF:** a 4-page bundle (full or half resolution) overflowed the model context in the Playground ("This chat has filled the model's context"), so the baseline reads one 2x2 contact sheet image. This is itself a reason to read each document with its own step.
- **Rate limits:** running more than about 2 claims (8 model steps) per minute returned HTTP 429, and parallel model steps once returned a server error. The workflow runs its 4 Extract steps one after another with 2 retries each. Batches of 2 claims ran cleanly.
- **Test set limits:** all documents are typed synthetic pages from one generator (plus one handwriting-style font, one Hindi-English page). Real scans of real forms will be messier; the 25 cases are a smoke test, not a benchmark. The rules were written once and tested on C01 only before the full run.
""")
open(os.path.join(ROOT, "results.md"), "w").write("\n".join(L) + "\n")
print(f"full {fa}/{n}  baseline {ba}/{n}  clean-held full {fc} base {bc}  problem-approved full {fp} base {bp}")
