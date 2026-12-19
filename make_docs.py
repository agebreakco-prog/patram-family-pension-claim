#!/usr/bin/env python3
"""Generate synthetic family-pension-claim document sets (all data fictional).

Writes docs/<case_id>/{claim_form,death_cert,ppo,passbook}.png and tests/cases.csv.
Every case has its expected outcome written here, before any workflow run.
"""
import csv
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__))
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
W, H = 1240, 1754  # A4 at 150 dpi

BASE = [
    # pensioner, claimant (spouse), relation, ppo, retire, death, acct, ifsc, bank, city
    ("Ramesh Kumar Verma", "Sunita Verma", "Wife", "PPO/DL/2011/048213", "31-03-2011", "14-09-2026", "30112045567", "SBIN0001234", "State Bank of India", "New Delhi"),
    ("Abdul Rahim Shaikh", "Nasreen Shaikh", "Wife", "PPO/MH/2009/117045", "30-06-2009", "02-11-2026", "52100078812", "BKID0005210", "Bank of India", "Pune"),
    ("Lakshmi Narayanan", "Kamala Narayanan", "Wife", "PPO/TN/2014/093377", "31-05-2014", "21-10-2026", "60440012239", "IOBA0000604", "Indian Overseas Bank", "Chennai"),
    ("Gurpreet Kaur Sandhu", "Harjit Singh Sandhu", "Husband", "PPO/PB/2016/021590", "31-12-2016", "08-08-2026", "11223300457", "PUNB0112200", "Punjab National Bank", "Ludhiana"),
    ("Joseph Thomas", "Mary Joseph", "Wife", "PPO/KL/2012/064821", "30-04-2012", "27-07-2026", "40201000913", "CNRB0004020", "Canara Bank", "Kochi"),
]

# case_id, base index, mutation, expected outcome, reason
CASES = [
    ("C01", 0, None, "APPROVE", "clean set"),
    ("C02", 1, None, "APPROVE", "clean set"),
    ("C03", 2, None, "APPROVE", "clean set"),
    ("C04", 3, None, "APPROVE", "clean set, husband as nominee"),
    ("C05", 4, None, "APPROVE", "clean set"),
    ("C06", 0, "name_variant", "APPROVE", "'R. K. Verma' on death certificate = same person (initials)"),
    ("C07", 1, "missing_passbook", "RETURN", "passbook not included: a blank page sits in its slot"),
    ("C08", 2, "wrong_doc", "RETURN", "electricity bill uploaded instead of death certificate"),
    ("C09", 3, "nominee_mismatch", "REVIEW", "claimant is not the nominee named on the PPO"),
    ("C10", 4, "account_mismatch", "RETURN", "account number on form differs from passbook"),
    ("C11", 0, "death_before_retire", "REVIEW", "date of death earlier than retirement date"),
    ("C12", 1, "ppo_typo", "RETURN", "PPO number on claim form has one wrong digit"),
    ("C13", 2, "blur_death_cert", "REVIEW", "death certificate unreadable (heavy blur) -> must abstain"),
    ("C14", 3, "rotated_ppo", "APPROVE", "PPO scanned 90 degrees rotated, otherwise clean"),
    ("C15", 4, "low_contrast_passbook", "APPROVE", "faded passbook photocopy, still readable"),
    ("C16", 0, "date_mismatch", "RETURN", "date of death on form differs from certificate"),
    ("C17", 1, "ifsc_mismatch", "RETURN", "IFSC on form differs from passbook"),
    ("C18", 2, "stamp_over_date", "APPROVE", "registrar seal stamped across the date of death, still readable"),
    ("C19", 3, "bilingual", "APPROVE", "death certificate with Hindi-English (Devanagari) labels, otherwise clean"),
]


# Devanagari needs its own font; DejaVu has no Hindi glyphs. Nirmala UI ships with Windows.
FONT_HI = next((f for f in ["/mnt/c/Windows/Fonts/Nirmala.ttf", "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf"]
                if os.path.exists(f)), None)


def font(size, bold=False, text=""):
    if FONT_HI and any("\u0900" <= ch <= "\u097f" for ch in str(text)):
        return ImageFont.truetype(FONT_HI, size)
    return ImageFont.truetype(FONT_B if bold else FONT, size)


def page(title, subtitle):
    im = Image.new("RGB", (W, H), (252, 250, 244))
    d = ImageDraw.Draw(im)
    d.rectangle([40, 40, W - 40, H - 40], outline=(60, 60, 60), width=3)
    d.text((W // 2, 110), title, font=font(40, True), fill=(20, 20, 20), anchor="mm")
    d.text((W // 2, 165), subtitle, font=font(24, text=subtitle), fill=(60, 60, 60), anchor="mm")
    d.line([80, 200, W - 80, 200], fill=(60, 60, 60), width=2)
    d.text((W // 2, H - 80), "SPECIMEN - SYNTHETIC TEST DOCUMENT - NOT VALID", font=font(20), fill=(170, 30, 30), anchor="mm")
    return im, d


def fields(d, rows, y=260, label_w=470):
    for label, value in rows:
        d.text((90, y), label, font=font(26, text=label), fill=(50, 50, 50))
        d.text((90 + label_w, y), str(value), font=font(28), fill=(10, 10, 60))
        d.line([90 + label_w, y + 38, W - 90, y + 38], fill=(180, 180, 180), width=1)
        y += 72
    return y


def claim_form(c):
    im, d = page("FORM 14 - CLAIM FOR FAMILY PENSION", "To the Branch Manager / Pension Disbursing Bank")
    y = fields(d, [
        ("Name of claimant", c["claimant"]),
        ("Relationship to pensioner", c["relation"]),
        ("Name of deceased pensioner", c["pensioner"]),
        ("PPO number", c["ppo_form"]),
        ("Date of death", c["death_form"]),
        ("Claimant bank account no.", c["acct_form"]),
        ("IFSC", c["ifsc_form"]),
        ("Bank / branch", f'{c["bank"]}, {c["city"]}'),
        ("Address", f'14 Gandhi Nagar, {c["city"]}'),
    ])
    d.text((90, y + 40), "I declare that the particulars above are true.", font=font(24), fill=(40, 40, 40))
    d.text((90, y + 140), f'Signature of claimant: {c["claimant"].split()[0]}', font=font(26), fill=(10, 10, 60))
    d.text((90, y + 200), f'Place: {c["city"]}     Date: 20-12-2026', font=font(24), fill=(40, 40, 40))
    return im


def death_cert(c, bilingual=False):
    sub = "मृत्यु प्रमाण पत्र / Death Certificate" if bilingual else "Issued under Section 12/17 of the RBD Act, 1969"
    im, d = page("GOVERNMENT OF INDIA - DEATH CERTIFICATE", sub)
    lab = (lambda h, e: f"{h} / {e}") if bilingual else (lambda h, e: e)
    fields(d, [
        (lab("नाम", "Name of deceased"), c["deceased"]),
        (lab("लिंग", "Sex"), c["sex"]),
        (lab("मृत्यु की तिथि", "Date of death"), c["death_cert"]),
        (lab("मृत्यु का स्थान", "Place of death"), c["city"]),
        ("Registration no.", f'D-{c["city"][:3].upper()}-2026-{random.randint(10000, 99999)}'),
        ("Date of registration", "18-12-2026"),
        ("Issuing authority", f'Registrar of Births & Deaths, {c["city"]}'),
    ], label_w=520)
    return im


def ppo(c):
    im, d = page("PENSION PAYMENT ORDER", "Central Pension Accounting Office (specimen)")
    fields(d, [
        ("PPO number", c["ppo"]),
        ("Name of pensioner", c["pensioner"]),
        ("Date of retirement", c["retire"]),
        ("Basic pension (Rs/month)", f'{random.randint(18, 42) * 1000:,}'),
        ("Family pension nominee", c["nominee"]),
        ("Relationship of nominee", c.get("relation_ppo", c["relation"])),
        ("Disbursing bank", c["bank"]),
    ])
    return im


def passbook(c):
    im, d = page(c["bank"].upper(), "Savings Account Passbook - first page")
    fields(d, [
        ("Account holder", c["claimant"]),
        ("Account number", c["acct"]),
        ("IFSC", c["ifsc"]),
        ("Branch", c["city"]),
        ("Account type", "Savings (Pension)"),
        ("Opened on", "05-01-2005"),
    ])
    return im


def electricity_bill(c):
    im, d = page("ELECTRICITY BILL", "Distribution Company (specimen)")
    fields(d, [("Consumer name", c["pensioner"]), ("Consumer no.", "1100223344"), ("Bill month", "Nov 2026"),
                ("Units consumed", "212"), ("Amount due (Rs)", "1,840")])
    return im


def build(case_id, idx, mut):
    b = BASE[idx]
    c = dict(pensioner=b[0], claimant=b[1], relation=b[2], ppo=b[3], retire=b[4], death=b[5], acct=b[6], ifsc=b[7], bank=b[8], city=b[9])
    c.update(deceased=c["pensioner"], nominee=c["claimant"], ppo_form=c["ppo"], death_form=c["death"], death_cert=c["death"],
             acct_form=c["acct"], ifsc_form=c["ifsc"], sex="Female" if c["relation"] == "Husband" else "Male")
    if mut == "name_variant":
        p = c["pensioner"].split()
        c["deceased"] = f"{p[0][0]}. {p[1][0]}. {p[2]}"
    elif mut == "nominee_mismatch":
        c["nominee"] = "Manpreet Kaur Sandhu"
        c["relation_ppo"] = "Daughter"
    elif mut == "account_mismatch":
        c["acct_form"] = c["acct"][:-3] + "381"
    elif mut == "death_before_retire":
        c["death"] = c["death_form"] = c["death_cert"] = "11-02-2010"
    elif mut == "ppo_typo":
        c["ppo_form"] = c["ppo"][:-1] + str((int(c["ppo"][-1]) + 3) % 10)
    elif mut == "date_mismatch":
        c["death_form"] = "04-09-2026"
    elif mut == "ifsc_mismatch":
        c["ifsc_form"] = c["ifsc"][:-4] + "9999"

    out = os.path.join(ROOT, "docs", case_id)
    os.makedirs(out, exist_ok=True)
    docs = {"claim_form": claim_form(c), "ppo": ppo(c), "passbook": passbook(c),
            "death_cert": death_cert(c, bilingual=(mut == "bilingual"))}
    if mut == "missing_passbook":
        # the passbook slot holds a blank scan: the claimant did not include the passbook
        blank = Image.new("RGB", (W, H), (250, 249, 246))
        ImageDraw.Draw(blank).text((W // 2, H - 80), "SPECIMEN - SYNTHETIC TEST DOCUMENT - NOT VALID", font=font(20), fill=(170, 30, 30), anchor="mm")
        docs["passbook"] = blank
    if mut == "wrong_doc":
        docs["death_cert"] = electricity_bill(c)
    if mut == "blur_death_cert":
        docs["death_cert"] = docs["death_cert"].filter(ImageFilter.GaussianBlur(9))
    if mut == "stamp_over_date":
        st = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(st)
        sd.ellipse([520, 330, 820, 560], outline=(40, 60, 160, 150), width=8)
        sd.text((670, 445), "REGISTRAR\nSEAL", font=font(34, True), fill=(40, 60, 160, 140), anchor="mm", align="center")
        docs["death_cert"] = Image.alpha_composite(docs["death_cert"].convert("RGBA"), st).convert("RGB")
    if mut == "rotated_ppo":
        docs["ppo"] = docs["ppo"].rotate(90, expand=True, fillcolor=(255, 255, 255))
    if mut == "low_contrast_passbook":
        docs["passbook"] = Image.blend(docs["passbook"], Image.new("RGB", docs["passbook"].size, (235, 232, 225)), 0.55)
    for name, im in docs.items():
        im.save(os.path.join(out, f"{name}.png"), optimize=True)
    return sorted(docs)


def main():
    random.seed(20261219)
    os.makedirs(os.path.join(ROOT, "tests"), exist_ok=True)
    with open(os.path.join(ROOT, "tests", "cases.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case_id", "mutation", "documents", "expected_outcome", "reason"])
        for cid, idx, mut, exp, why in CASES:
            names = build(cid, idx, mut)
            w.writerow([cid, mut or "clean", ";".join(names), exp, why])
    print(f"{len(CASES)} cases written")


if __name__ == "__main__":
    main()
