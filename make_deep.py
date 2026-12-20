#!/usr/bin/env python3
"""Deep-read set D01-D04 (all data fictional): harder pages that test Patram beyond plain OCR.

Writes docs/<case>/{death_cert,ppo,statement}.png, tests/deep_cases.csv and tests/deep_truth.json.
Expected outcomes and every ground-truth value are fixed here BEFORE any Playground run.

What each case adds over the main set:
  D01 PPO with a family-details TABLE (3 rows, nominee marked) + a passbook STATEMENT table; clean -> APPROVE
  D02 death certificate printed only in Hindi (Devanagari name, Devanagari digits) -> Patram must transliterate -> APPROVE
  D03 pension credited twice AFTER the date of death (overpayment to recover), statement photographed at an angle
      with a shadow, registration no. smudged (field-level abstention expected) -> REVIEW
  D04 death certificate filled in by hand, skewed faded scan; the nominee is the 2nd row of the family table
      (spouse died earlier); the account holder is the son, not the nominee -> REVIEW
"""
import csv
import io
import json
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

import make_docs as md

ROOT = md.ROOT
W, H = md.W, md.H
HAND = next((f for f in ["/mnt/c/Windows/Fonts/Inkfree.ttf", "/mnt/c/Windows/Fonts/segoepr.ttf"] if os.path.exists(f)), None)
DEV = str.maketrans("0123456789", "०१२३४५६७८९")

CASES = [
    # id, base idx, expected, reason
    ("D01", 0, "APPROVE", "clean; nominee read from a 3-row family table; statement credits all before death"),
    ("D02", 1, "APPROVE", "death certificate only in Hindi (Devanagari name, Devanagari digits); must be transliterated and matched to the English PPO"),
    ("D03", 2, "REVIEW", "two monthly pension credits after the date of death (overpayment Rs 2 x pension); statement is a tilted phone photo with shadow; registration no. smudged"),
    ("D04", 3, "REVIEW", "handwritten death certificate on a skewed faded scan; spouse died earlier so the nominee is the daughter (row 2); passbook holder is the son -> not the nominee"),
]

FAMILY = {
    "D01": [("Sunita Verma", "Wife", "12-04-1958", "Yes", ""), ("Amit Verma", "Son", "03-01-1984", "No", ""),
            ("Neha Verma", "Daughter", "19-08-1987", "No", "")],
    "D02": [("Nasreen Shaikh", "Wife", "25-06-1955", "Yes", ""), ("Imran Shaikh", "Son", "11-11-1980", "No", "")],
    "D03": [("Kamala Narayanan", "Wife", "02-02-1960", "Yes", ""), ("Arun Narayanan", "Son", "15-07-1986", "No", "")],
    "D04": [("Harjit Singh Sandhu", "Husband", "09-09-1954", "No", "died 03-2019"),
            ("Manpreet Kaur Sandhu", "Daughter", "21-05-1990", "Yes", "disabled, lifelong"),
            ("Jaspreet Singh Sandhu", "Son", "30-10-1982", "No", "")],
}
NAME_HI = {"D02": "अब्दुल रहीम शेख"}
PLACE_HI = {"D02": "पुणे"}
HOLDER = {"D01": "Sunita Verma", "D02": "Nasreen Shaikh", "D03": "Kamala Narayanan", "D04": "Jaspreet Singh Sandhu"}
PENSION = {"D01": 31000, "D02": 27500, "D03": 24000, "D04": 36500}
CREDIT_DATES = {
    "D01": ["01-07-2026", "01-08-2026", "01-09-2026"],              # death 14-09-2026
    "D02": ["01-09-2026", "01-10-2026", "01-11-2026"],              # death 02-11-2026
    "D03": ["01-09-2026", "01-10-2026", "01-11-2026", "01-12-2026"],  # death 21-10-2026 -> 2 after death
    "D04": ["01-06-2026", "01-07-2026", "01-08-2026"],              # death 08-08-2026
}


def base(idx):
    b = md.BASE[idx]
    return dict(pensioner=b[0], claimant=b[1], relation=b[2], ppo=b[3], retire=b[4], death=b[5], acct=b[6], ifsc=b[7], bank=b[8], city=b[9])


def reg_no(c):
    return f'D-{c["city"][:3].upper()}-2026-{random.randint(10000, 99999)}'


def death_cert(cid, c, reg):
    if cid == "D02":  # Hindi only: every label and value in Devanagari (Nirmala UI / Noto Sans Devanagari)
        hi = lambda size: ImageFont.truetype(md.FONT_HI, size)
        im = Image.new("RGB", (W, H), (252, 250, 244))
        d = ImageDraw.Draw(im)
        d.rectangle([40, 40, W - 40, H - 40], outline=(60, 60, 60), width=3)
        d.text((W // 2, 110), "भारत सरकार - मृत्यु प्रमाण पत्र", font=hi(44), fill=(20, 20, 20), anchor="mm")
        d.text((W // 2, 165), "जन्म और मृत्यु रजिस्ट्रीकरण अधिनियम, 1969 की धारा 12/17 के अंतर्गत जारी", font=hi(24), fill=(60, 60, 60), anchor="mm")
        d.line([80, 200, W - 80, 200], fill=(60, 60, 60), width=2)
        d.text((W // 2, H - 80), "SPECIMEN - SYNTHETIC TEST DOCUMENT - NOT VALID", font=md.font(20), fill=(170, 30, 30), anchor="mm")
        y = 260
        for label, value in [("मृतक का नाम", NAME_HI[cid]), ("लिंग", "पुरुष"), ("मृत्यु की तिथि", c["death"].translate(DEV)),
                             ("मृत्यु का स्थान", PLACE_HI[cid]), ("पंजीकरण संख्या", reg), ("पंजीकरण की तिथि", "18-11-2026".translate(DEV)),
                             ("जारीकर्ता", "रजिस्ट्रार, जन्म एवं मृत्यु, " + PLACE_HI[cid])]:
            d.text((90, y), label, font=hi(28), fill=(50, 50, 50))
            d.text((560, y - 2), value, font=hi(30), fill=(10, 10, 60))
            d.line([560, y + 42, W - 90, y + 42], fill=(180, 180, 180), width=1)
            y += 76
        return im
    im, d = md.page("GOVERNMENT OF INDIA - DEATH CERTIFICATE", "Issued under Section 12/17 of the RBD Act, 1969")
    rows = [("Name of deceased", c["pensioner"]), ("Sex", "Female" if c["relation"] == "Husband" else "Male"),
            ("Date of death", c["death"]), ("Place of death", c["city"]), ("Registration no.", reg),
            ("Date of registration", "18-12-2026"), ("Issuing authority", f'Registrar of Births & Deaths, {c["city"]}')]
    if cid == "D04":  # labels printed, values written by hand
        hf = ImageFont.truetype(HAND, 36)
        y = 260
        for label, value in rows:
            d.text((90, y), label, font=md.font(26), fill=(50, 50, 50))
            d.text((610, y - 8), str(value) if label != "Issuing authority" else f'Registrar, {c["city"]}', font=hf, fill=(25, 35, 110))
            d.line([610, y + 38, W - 90, y + 38], fill=(180, 180, 180), width=1)
            y += 72
        return im
    md.fields(d, rows, label_w=520)
    if cid == "D03":  # ink blot over the registration number
        d.ellipse([600, 545, 1010, 600], fill=(30, 30, 45))
        d.ellipse([640, 530, 900, 615], fill=(35, 35, 50))
    return im


def ppo(cid, c):
    im, d = md.page("PENSION PAYMENT ORDER", "Central Pension Accounting Office (specimen)")
    y = md.fields(d, [("PPO number", c["ppo"]), ("Name of pensioner", c["pensioner"]), ("Date of retirement", c["retire"]),
                      ("Basic pension (Rs/month)", f'{PENSION[cid]:,}'), ("Disbursing bank", c["bank"])])
    y += 30
    d.text((90, y), "Part III - Details of family (Rule 54(12), CCS Pension Rules)", font=md.font(26, True), fill=(20, 20, 20))
    y += 50
    cols = [90, 460, 640, 840, 980, W - 90]
    heads = ["Name", "Relationship", "Date of birth", "Family pension nominee", "Remarks"]
    rowh = 64
    rows = FAMILY[cid]
    for r in range(len(rows) + 1):
        d.rectangle([cols[0], y + r * rowh, cols[-1], y + (r + 1) * rowh], outline=(60, 60, 60), width=2)
    for x in cols[1:-1]:
        d.line([x, y, x, y + (len(rows) + 1) * rowh], fill=(60, 60, 60), width=2)
    for k, h in enumerate(heads):
        f = md.font(18, True) if k != 3 else md.font(15, True)
        d.text((cols[k] + 8, y + 18), h if k != 3 else "Family pension\nnominee", font=f, fill=(20, 20, 20))
    for r, row in enumerate(rows, start=1):
        for k, v in enumerate(row):
            d.text((cols[k] + 8, y + r * rowh + 18), v, font=md.font(21), fill=(10, 10, 60))
    return im


def statement(cid, c, holder):
    im, d = md.page(c["bank"].upper(), "Savings Account Passbook - statement of transactions")
    y = md.fields(d, [("Account holder", holder), ("Account number", c["acct"]), ("IFSC", c["ifsc"])], y=240)
    y += 20
    cols = [90, 300, 760, 960, W - 90]
    heads = ["Date", "Description", "Debit (Rs)", "Credit (Rs)"]
    txns = []
    bal = 84210
    others = [("ATM WDL KAROL BAGH", 5000, None), ("INT CREDIT SB", None, 612), ("UPI/ELECTRICITY BILL", 1840, None)]
    for k, dt in enumerate(CREDIT_DATES[cid]):
        txns.append((dt, f"PENSION {dt[3:5]}/{dt[6:]} CPAO", None, PENSION[cid]))
        o = others[k % 3]
        txns.append((dt[:2].replace("01", "07") + dt[2:], o[0], o[1], o[2]))
    rowh = 58
    for r in range(len(txns) + 1):
        d.rectangle([cols[0], y + r * rowh, cols[-1], y + (r + 1) * rowh], outline=(80, 80, 80), width=1)
    for x in cols[1:-1]:
        d.line([x, y, x, y + (len(txns) + 1) * rowh], fill=(80, 80, 80), width=1)
    for k, h in enumerate(heads):
        d.text((cols[k] + 8, y + 16), h, font=md.font(20, True), fill=(20, 20, 20))
    for r, (dt, desc, dr, cr) in enumerate(txns, start=1):
        vals = [dt, desc, f"{dr:,}" if dr else "", f"{cr:,}" if cr else ""]
        for k, v in enumerate(vals):
            d.text((cols[k] + 8, y + r * rowh + 15), v, font=md.font(20), fill=(10, 10, 60))
    y += (len(txns) + 1) * rowh + 30
    total = PENSION[cid] * len(CREDIT_DATES[cid])
    d.text((90, y), f"Total pension credited on this page (Rs): {total:,}", font=md.font(24, True), fill=(20, 20, 20))
    return im


def phone_photo(im):
    """tilt + perspective + shadow gradient + JPEG, like a phone photo of a passbook on a table"""
    w, h = im.size
    bg = Image.new("RGB", (w + 160, h + 160), (120, 105, 90))
    bg.paste(im, (80, 80))
    bg = bg.transform(bg.size, Image.PERSPECTIVE, (1.02, 0.04, -40, 0.015, 1.0, -30, 0.00002, 0.00001), resample=Image.BICUBIC)
    bg = bg.rotate(-4, expand=False, fillcolor=(120, 105, 90), resample=Image.BICUBIC)
    shade = Image.linear_gradient("L").resize(bg.size).point(lambda v: 255 - int(v * 0.45))
    bg = Image.composite(bg, Image.new("RGB", bg.size, (40, 35, 30)), shade)
    b = io.BytesIO(); bg.save(b, "JPEG", quality=35); b.seek(0)
    return Image.open(b).convert("RGB")


def faded_skew(im):
    im = Image.blend(im, Image.new("RGB", im.size, (232, 228, 218)), 0.35).rotate(3, expand=True, fillcolor=(240, 240, 240), resample=Image.BICUBIC)
    b = io.BytesIO(); im.save(b, "JPEG", quality=40); b.seek(0)
    return Image.open(b).convert("RGB")


def main():
    random.seed(20261220_2)
    truth = {}
    with open(os.path.join(ROOT, "tests", "deep_cases.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case_id", "documents", "expected_outcome", "reason"])
        for cid, idx, exp, why in CASES:
            c = base(idx)
            reg = reg_no(c)
            docs = {"death_cert": death_cert(cid, c, reg), "ppo": ppo(cid, c), "statement": statement(cid, c, HOLDER[cid])}
            if cid == "D03":
                docs["statement"] = phone_photo(docs["statement"])
            if cid == "D04":
                docs["death_cert"] = faded_skew(docs["death_cert"])
            out = os.path.join(ROOT, "docs", cid)
            os.makedirs(out, exist_ok=True)
            for name, im in docs.items():
                im.save(os.path.join(out, f"{name}.png"), optimize=True)
            nominee = next(r for r in FAMILY[cid] if r[3] == "Yes")
            after = [d for d in CREDIT_DATES[cid] if d[6:] + d[3:5] + d[:2] > c["death"][6:] + c["death"][3:5] + c["death"][:2]]
            truth[cid] = {
                "expected": exp,
                "e1": {"name_as_printed": NAME_HI.get(cid, c["pensioner"]), "deceased_name_english": c["pensioner"],
                       "date_of_death": c["death"], "registration_number": None if cid == "D03" else reg, "cause_of_death": None},
                "e2": {"ppo_number": c["ppo"], "pensioner_name": c["pensioner"], "retirement_date": c["retire"],
                       "nominee_name": nominee[0], "nominee_relation": nominee[1],
                       "family": [dict(name=r[0], relation=r[1], date_of_birth=r[2], nominee=r[3]) for r in FAMILY[cid]]},
                "e3": {"account_holder": HOLDER[cid], "account_number": c["acct"],
                       "pension_credits": [dict(date=d, amount=PENSION[cid]) for d in CREDIT_DATES[cid]],
                       "total_pension_credited": PENSION[cid] * len(CREDIT_DATES[cid]),
                       "last_pension_credit_date": CREDIT_DATES[cid][-1]},
                "credits_after_death": after, "overpayment_rs": PENSION[cid] * len(after),
            }
            w.writerow([cid, "death_cert;ppo;statement", exp, why])
    json.dump(truth, open(os.path.join(ROOT, "tests", "deep_truth.json"), "w"), indent=1, ensure_ascii=False)
    print(len(CASES), "deep cases written")


if __name__ == "__main__":
    main()
