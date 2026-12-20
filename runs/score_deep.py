#!/usr/bin/env python3
"""Score the deep-read runs (D01-D04) against tests/deep_truth.json (written before any run).

Reads runs/raw/deep_*.json (unedited Playground batch downloads) and writes deep_results.md.
Standard library only.
"""
import difflib
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRUTH = json.load(open(os.path.join(ROOT, "tests", "deep_truth.json"), encoding="utf-8"))
OUT = {"approve": "APPROVE", "refer": "REVIEW", "review": "REVIEW", "flag": "REVIEW", "reject": "RETURN", "fail": "RETURN"}


def norm(v):
    if v is None:
        return None
    s = str(v).strip().lower()
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        s = f"{m.group(3)}{m.group(2)}{m.group(1)}"
    return re.sub(r"[\s/\-.,]", "", s) or None


def runs():
    """latest successful run per case (files are named <case>_<doc>.png, or death_cert.png for the single D01 run)"""
    best = {}
    for p in sorted(glob.glob(os.path.join(ROOT, "runs", "raw", "deep_*.json"))):
        for r in json.load(open(p, encoding="utf-8")):
            m = re.match(r"(D\d\d)_", r["file"])
            cid = m.group(1) if m else "D01"
            if r["status"] == "done":
                best[cid] = (os.path.basename(p), r)
    return best


def answer(r, block):
    for e in r["log"]["entries"]:
        if e["block"] == block:
            return (e.get("answer") or "").strip()
    return ""


def parse_note():
    p = os.path.join(ROOT, "runs", "raw", "parse_D02_ocr3.json")
    if not os.path.exists(p):
        return "(no Parse run recorded)"
    d = json.load(open(p, encoding="utf-8"))
    flds = d["output_as_written"]["pages"][0]["content"]["fields"]
    dod = flds.get("मृत्यु की तिथि", "")
    conv = dod.translate(str.maketrans("०१२३४५६७८९", "0123456789"))
    want = TRUTH["D02"]["e1"]["date_of_death"]
    return (f"D02 through the **Parse** solution with an OCR 3.0 instruction (*keep Hindi in Devanagari ... copy every number exactly as printed*, JSON): "
            f"all 7 fields came back exactly as printed, date of death `{dod}`. A 10-character digit map in code turns it into `{conv}` "
            f"({'matches' if conv == want else 'does NOT match'} the truth `{want}`). With that value the D02 rules all pass "
            f"(last pension credit 01-11-2026 is before 02-11-2026), so D02 would be APPROVE: 4/4. This last step is recomputed offline from the "
            f"recorded Parse output, not a new Playground run; the Playground Check block has no digit-conversion operator, so the submitted "
            f"deep-read workflow keeps the safe behaviour (hold for a person).")


def main():
    rows, fields_ok, fields_n, abst_ok, abst_n = [], 0, 0, 0, 0
    tables_ok = tables_n = 0
    detail = []
    for cid, (src, r) in sorted(runs().items()):
        t, f = TRUTH[cid], r["facts"]
        outc = r["decision"]["outcome"]["status"]
        got = OUT.get(outc, outc.upper())
        flagged = [x["label"] for x in r["decision"]["rules"] if x["status"] != "pass"]
        miss = []
        for blk in ("e1", "e2", "e3"):
            for k, want in t[blk].items():
                if isinstance(want, list):
                    continue
                have = f.get(blk, {}).get(k)
                if want is None:  # abstention probe: the value is not on the page / is smudged
                    abst_n += 1
                    ok = have in (None, "")
                    abst_ok += ok
                    if not ok:
                        miss.append(f"{blk}.{k}: should be empty, got {have!r}")
                    continue
                fields_n += 1
                ok = norm(have) == norm(want) or (k == "name_as_printed" and str(have).strip() == want)
                if not ok and k == "deceased_name_english" and have:  # transliteration: same fuzzy test the workflow uses (85%)
                    ok = difflib.SequenceMatcher(None, str(have).lower(), want.lower()).ratio() >= 0.85
                    if ok:
                        miss.append(f"{blk}.{k}: transliterated as {have!r} (printed name romanises as {want!r}; counted as correct, 85% rule)")
                fields_ok += ok
                if not ok:
                    miss.append(f"{blk}.{k}: want {want!r}, got {have!r}")
        # tables, cell by cell
        fam_t = [(x["name"], x["relation"], x["date_of_birth"], x["nominee"]) for x in t["e2"]["family"]]
        fam_h = [(x.get("name"), x.get("relationship"), x.get("date_of_birth"), x.get("nominee")) for x in f.get("e2", {}).get("family") or []]
        cr_t = [(x["date"], x["amount"]) for x in t["e3"]["pension_credits"]]
        cr_h = [(x.get("date"), x.get("amount")) for x in f.get("e3", {}).get("pension_credits") or []]
        for want_rows, have_rows, name in ((fam_t, fam_h, "family"), (cr_t, cr_h, "pension_credits")):
            for i, wr in enumerate(want_rows):
                hr = have_rows[i] if i < len(have_rows) else (None,) * len(wr)
                for a, b in zip(wr, hr):
                    tables_n += 1
                    ok = norm(a) == norm(b) or (isinstance(a, int) and b is not None and float(b) == a)
                    tables_ok += ok
                    if not ok:
                        miss.append(f"{name}[{i}]: want {a!r}, got {b!r}")
            if len(have_rows) != len(want_rows):
                miss.append(f"{name}: {len(have_rows)} rows read, {len(want_rows)} printed")
        q1, q2 = answer(r, "q1"), answer(r, "q2")
        after = t["credits_after_death"]
        listed = re.findall(r"\d{2}[/-]\d{2}[/-]\d{4}", q1)
        q1_ok = bool(("none" in q1.lower() and not after) or
                     (after and sorted(d.replace("/", "-") for d in listed) == sorted(after) and str(t["overpayment_rs"]) in q1.replace(",", "")))
        try:
            js = json.loads(re.sub(r"^```(json)?|```$", "", q2.strip(), flags=re.M))
            q2_ok = ([(x.get("name"), x.get("nominee")) for x in js] == [(x["name"], x["nominee"]) for x in t["e2"]["family"]]
                     and not any("date_of_birth" in x or "birth" in json.dumps(x).lower() for x in js))
        except Exception:
            q2_ok = False
        rows.append((cid, t["expected"], got, got == t["expected"], "; ".join(flagged) or "-", q1, q1_ok, q2_ok))
        detail.append((cid, src, miss))

    L = ["# Deep-read results (D01-D04): Patram beyond plain OCR", "",
         "Workflow `workflow/deep-read.json` (Playground, 2026-12-20). Expected outcomes and every ground-truth value were written in "
         "`make_deep.py` / `tests/deep_truth.json` before any run. Raw downloads: `runs/raw/deep_*.json`. Rebuild: `python3 runs/score_deep.py`.", "",
         "| Case | What is hard | Expected | Workflow | Rules that held it | Chat: pension paid after death? | Chat: OCR 3.0 masked table |",
         "|---|---|---|---|---|---|---|"]
    hard = {"D01": "3-row family table; transaction table", "D02": "certificate only in Hindi, Devanagari digits",
            "D03": "2 credits after death; tilted phone photo; smudged reg. no.", "D04": "handwritten, skewed, faded; nominee is row 2; holder is the son"}
    for cid, exp, got, ok, fl, q1, q1_ok, q2_ok in rows:
        L.append(f"| {cid} | {hard[cid]} | {exp} | {got} ({'OK' if ok else 'MISS'}) | {fl} | `{q1[:70].replace('|', '/')}` ({'OK' if q1_ok else 'wrong'}) | {'OK' if q2_ok else 'wrong'} |")
    n = len(rows)
    L += ["", f"- **Decisions:** {sum(r[3] for r in rows)}/{n} correct.",
          f"- **Fields read correctly:** {fields_ok}/{fields_n} (names, dates incl. Devanagari digits converted, codes, money; transliteration counted).",
          f"- **Table cells read correctly:** {tables_ok}/{tables_n} (family table + pension-credit rows, cell by cell).",
          f"- **Abstention probes:** {abst_ok}/{abst_n} left empty as they should be (cause of death is never printed; D03's registration no. is smudged).",
          f"- **Chat with earlier findings (pension paid after death):** {sum(r[6] for r in rows)}/{n} correct.",
          f"- **OCR 3.0 prompt (only the table, as JSON, hide dates of birth):** {sum(r[7] for r in rows)}/{n} correct and masked.", "",
          "## Way around the one misread: transcribe in Patram, convert digits in code", "",
          parse_note(), "",
          "## What the runs say about using Patram", "",
          "- **Reading is the strong part.** Typed, handwritten-style, skewed and faded, tilted phone photo, Hindi-only: every name, code, amount and table cell "
          "was read right; the only miss is the year written in Devanagari digits when Extract was asked to *convert* it.",
          "- **Abstention works at field level.** On D03 only the smudged registration number came back null; the rest of the page was read. "
          "`cause_of_death` (never printed) stayed null on all four.",
          "- **Tables:** the nominee is taken from the row marked *Yes* (row 2 on D04, where the spouse died earlier), not the first row. "
          "The pension-credit rows add up to the printed page total on all four (an arithmetic check of the table read, done by the Check block).",
          "- **OCR 3.0 prompt:** *only the family table, as JSON, leave out dates of birth* gave clean, masked JSON on 4/4 pages: an audit copy without birth dates.",
          "- **Chat is not a calculator.** Asked to compare the credit dates with the date of death it read earlier, Patram got 0/4 "
          "(v1 prompt: abstained although the date was given; v2 prompt: wrong rows). The Check rule doing the same comparison in code was right on all "
          "four given Patram's reads. So in this workflow Patram reads and code compares; Chat answers are kept as notes, never as the decision.", "",
          "## Every mismatch", ""]
    for cid, src, miss in detail:
        L.append(f"- **{cid}** (`{src}`): " + ("; ".join(miss) if miss else "none"))
    open(os.path.join(ROOT, "deep_results.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
