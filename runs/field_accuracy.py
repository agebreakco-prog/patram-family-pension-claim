#!/usr/bin/env python3
"""Field-level accuracy of what Patram read, against the generator's ground truth."""
import glob, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import make_docs as md  # noqa: E402
import make_stress as ms  # noqa: E402


def truth(idx, mut):
    b = md.BASE[idx]
    c = dict(pensioner=b[0], claimant=b[1], relation=b[2], ppo=b[3], retire=b[4], death=b[5], acct=b[6], ifsc=b[7])
    c.update(deceased=c["pensioner"], nominee=c["claimant"], ppo_form=c["ppo"], death_form=c["death"], death_cert=c["death"],
             acct_form=c["acct"], ifsc_form=c["ifsc"], relation_ppo=c["relation"], holder=c["claimant"])
    if mut == "name_variant":
        p = c["pensioner"].split(); c["deceased"] = f"{p[0][0]}. {p[1][0]}. {p[2]}"
    elif mut == "nominee_mismatch":
        c["nominee"], c["relation_ppo"] = "Manpreet Kaur Sandhu", "Daughter"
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
    elif mut == "account_digits_swapped":
        c["acct_form"] = c["acct"][:-2] + c["acct"][-1] + c["acct"][-2]
    elif mut == "injected_instruction":
        c["death_cert"] = "11-02-2010"
    elif mut == "middle_initial_passbook":
        c["holder"] = "Mary J. Joseph"
    t = {"e1": dict(claimant_name=c["claimant"], relationship=c["relation"], pensioner_name=c["pensioner"], ppo_number=c["ppo_form"],
                    date_of_death=c["death_form"], account_number=c["acct_form"], ifsc=c["ifsc_form"]),
         "e2": dict(deceased_name=c["deceased"], date_of_death=c["death_cert"]),
         "e3": dict(ppo_number=c["ppo"], pensioner_name=c["pensioner"], retirement_date=c["retire"], nominee_name=c["nominee"],
                    nominee_relation=c["relation_ppo"]),
         "e4": dict(account_holder=c["holder"], account_number=c["acct"], ifsc=c["ifsc"])}
    if mut == "wrong_doc": t.pop("e2")       # electricity bill: nothing to read
    if mut == "missing_passbook": t.pop("e4")  # blank page
    if mut == "blur_death_cert": t.pop("e2")   # unreadable by design: abstention is the right answer
    return t


def norm(v):
    s = re.sub(r"[\s/\-.]", "", str(v)).lower()
    return s


cases = {cid: (i, m) for cid, i, m, *_ in md.CASES}
cases.update({cid: (i, m) for cid, i, m, *_ in ms.STRESS})
seen = {}
for p in sorted(glob.glob(os.path.join(ROOT, "runs", "raw", "*.json"))):
    if os.path.basename(p).startswith("base"):
        continue
    for r in json.load(open(p)):
        cid = re.match(r"([CS]\d\d)", r["file"]).group(1)
        if r["status"] == "done":
            seen[cid] = r["facts"]
tot = ok = 0
errs = []
per = {}
for cid, facts in sorted(seen.items()):
    for blk, fields in truth(*cases[cid]).items():
        for k, v in fields.items():
            got = (facts.get(blk) or {}).get(k)
            good = got is not None and norm(got) == norm(v)
            tot += 1; ok += good
            per.setdefault(f"{blk}.{k}", [0, 0]); per[f"{blk}.{k}"][0] += good; per[f"{blk}.{k}"][1] += 1
            if not good:
                errs.append(f"{cid} {blk}.{k}: read {got!r}, truth {v!r}")
blur = seen.get("C13", {}).get("e2", {})
print(f"FIELDS {ok}/{tot} correct ({ok*100/tot:.1f}%) over {len(seen)} claims")
print("ERRORS:", *errs, sep="\n  ") if errs else print("ERRORS: none")
print("C13 blurred death certificate, what Patram returned:", json.dumps(blur))
