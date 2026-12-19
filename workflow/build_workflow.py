#!/usr/bin/env python3
"""Write the Playground workflow JSON files (full workflow + naive baseline).

Import them in the BharatGen Playground: Templates -> Import a file...
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ABSTAIN = " Leave it empty if you cannot read it clearly; never guess."


def doc(i, title, expected, after):
    return {"id": i, "title": title, "type": "document", "expected": expected, "verify": False,
            "onMismatch": "stop", "sample": None, "fileName": None, "slot": title, "batch": True, "after": after}


def f(key, kind, hint):
    return {"key": key, "kind": kind, "hint": hint}


def title_fields():
    return [
        f("document_title", "str", "the title and the subtitle printed at the top of the page, joined with ' / '. Empty if the page is blank."),
        f("is_legible", "bool", "false if the page is too blurred, faded or damaged to read its values with confidence, true otherwise"),
    ]


def extract(i, title, d, fields, prev=None):
    # one model call at a time (parallel calls hit a server error in testing), retried twice on failure
    return {"id": i, "title": title, "after": [d] + ([prev] if prev else []), "type": "extract", "doc": d,
            "pages": {"mode": "all", "list": ""}, "fields": fields, "when": None,
            "onError": {"mode": "stop", "retries": 2}}


_n = [0]


def rule(field, op, severity, value="", other="", value2="", label=None):
    _n[0] += 1
    r = {"id": f"r{_n[0]:02d}", "field": field, "op": op, "value": value, "value2": value2,
         "other": other, "severity": severity}
    if label:
        r["label"] = label
    return r


def full():
    blocks = [
        doc("d1", "Claim form", "Form 14, claim for family pension, filled in by the claimant", []),
        doc("d2", "Death certificate", "death certificate of the pensioner", ["d1"]),
        doc("d3", "Pension Payment Order", "Pension Payment Order (PPO) of the deceased pensioner", ["d2"]),
        doc("d4", "Bank passbook", "first page of the claimant's bank passbook", ["d3"]),
        extract("e1", "From the claim form", "d1", title_fields() + [
            f("claimant_name", "str", "Name of claimant, as written" + ABSTAIN),
            f("relationship", "str", "Relationship to pensioner, one word such as Wife or Husband" + ABSTAIN),
            f("pensioner_name", "str", "Name of deceased pensioner" + ABSTAIN),
            f("ppo_number", "code", "PPO number exactly as written, with the slashes" + ABSTAIN),
            f("date_of_death", "date", "Date of death written on the form" + ABSTAIN),
            f("account_number", "code", "Claimant bank account no., digits only" + ABSTAIN),
            f("ifsc", "code", "IFSC, 11 characters" + ABSTAIN),
        ]),
        extract("e2", "From the death certificate", "d2", prev="e1", fields=title_fields() + [
            f("deceased_name", "str", "Name of deceased, in English" + ABSTAIN),
            f("date_of_death", "date", "Date of death" + ABSTAIN),
            f("registration_number", "code", "Registration no." + ABSTAIN),
        ]),
        extract("e3", "From the PPO", "d3", prev="e2", fields=title_fields() + [
            f("ppo_number", "code", "PPO number exactly as printed, with the slashes" + ABSTAIN),
            f("pensioner_name", "str", "Name of pensioner" + ABSTAIN),
            f("retirement_date", "date", "Date of retirement" + ABSTAIN),
            f("nominee_name", "str", "Family pension nominee: the person's name" + ABSTAIN),
            f("nominee_relation", "str", "Relationship of nominee, one word such as Wife or Husband" + ABSTAIN),
        ]),
        extract("e4", "From the passbook", "d4", prev="e3", fields=title_fields() + [
            f("account_holder", "str", "Account holder name" + ABSTAIN),
            f("account_number", "code", "Account number, digits only" + ABSTAIN),
            f("ifsc", "code", "IFSC, 11 characters" + ABSTAIN),
        ]),
    ]
    rules = [
        # 0. right documents in the right slots (wrong or missing -> return to claimant)
        rule("e1.document_title", "present", "fail", label="Claim form uploaded"),
        rule("e1.document_title", "contains", "fail", value="family pension"),
        rule("e2.document_title", "present", "fail", label="Death certificate uploaded"),
        rule("e2.document_title", "contains", "fail", value="death certificate"),
        rule("e3.document_title", "present", "fail", label="PPO uploaded"),
        rule("e3.document_title", "contains", "fail", value="pension payment order"),
        rule("e4.document_title", "present", "fail", label="Passbook uploaded"),
        rule("e4.document_title", "contains", "fail", value="passbook"),
        # abstention: Patram says the page is not readable -> a person looks
        rule("e1.is_legible", "equals", "flag", value="true"),
        rule("e2.is_legible", "equals", "flag", value="true"),
        rule("e3.is_legible", "equals", "flag", value="true"),
        rule("e4.is_legible", "equals", "flag", value="true"),
        # R1 the dead person is the pensioner
        rule("e2.deceased_name", "name_match", "flag", other="e3.pensioner_name"),
        rule("e1.pensioner_name", "name_match", "fail", other="e3.pensioner_name"),
        # R2 PPO number
        rule("e1.ppo_number", "same_as", "fail", other="e3.ppo_number"),
        # R3 claimant is the nominee on the PPO
        rule("e1.claimant_name", "name_match", "flag", other="e3.nominee_name"),
        rule("e1.relationship", "same_as", "flag", other="e3.nominee_relation"),
        # R4 pension goes to the claimant's own account
        rule("e1.claimant_name", "name_match", "fail", other="e4.account_holder"),
        rule("e1.account_number", "same_as", "fail", other="e4.account_number"),
        rule("e1.ifsc", "same_as", "fail", other="e4.ifsc"),
        rule("e4.ifsc", "valid", "flag", value="ifsc"),
        # R5 dates
        rule("e1.date_of_death", "same_as", "fail", other="e2.date_of_death"),
        rule("e2.date_of_death", "after", "flag", other="e3.retirement_date"),
        rule("e2.date_of_death", "before", "flag"),
    ]
    blocks.append({"id": "c1", "title": "Family pension checks", "after": ["e1", "e2", "e3", "e4"],
                   "type": "check", "rules": rules, "when": None})
    return {
        "id": "fampen1", "name": "Family pension claim", "blocks": blocks, "version": 2,
        "real": [
            "Fetch the PPO and the e-PPO record from the CPAO / bank CPPC system instead of a scanned copy",
            "Verify the death certificate number on the state CRS (Civil Registration System) portal",
            "Validate the claimant's account with a penny-drop / account-validation call before the first credit",
            "Stop the deceased pensioner's pension and recover any credits made after the date of death",
        ],
    }


def baseline():
    blocks = [
        {"id": "d1", "title": "Claim bundle", "type": "document", "expected": "family pension claim papers",
         "verify": False, "onMismatch": "stop", "sample": None, "fileName": None, "slot": "Claim bundle",
         "batch": True, "after": []},
        extract("e1", "Read the bundle", "d1", [
            f("claimant_name", "str", ""), f("pensioner_name", "str", ""), f("deceased_name", "str", ""),
            f("ppo_on_form", "str", ""), f("ppo_on_ppo", "str", ""), f("nominee_name", "str", ""),
            f("account_on_form", "str", ""), f("account_on_passbook", "str", ""),
            f("ifsc_on_form", "str", ""), f("ifsc_on_passbook", "str", ""),
            f("death_date_on_form", "str", ""), f("death_date_on_certificate", "str", ""),
        ]),
    ]
    _n[0] = 0
    rules = [
        rule("e1.deceased_name", "same_as", "fail", other="e1.pensioner_name"),
        rule("e1.ppo_on_form", "same_as", "fail", other="e1.ppo_on_ppo"),
        rule("e1.claimant_name", "same_as", "fail", other="e1.nominee_name"),
        rule("e1.account_on_form", "same_as", "fail", other="e1.account_on_passbook"),
        rule("e1.ifsc_on_form", "same_as", "fail", other="e1.ifsc_on_passbook"),
        rule("e1.death_date_on_form", "same_as", "fail", other="e1.death_date_on_certificate"),
    ]
    blocks.append({"id": "c1", "title": "Match the fields", "after": ["e1"], "type": "check", "rules": rules, "when": None})
    return {"id": "fampenb", "name": "Family pension claim - naive baseline", "blocks": blocks, "version": 2, "real": []}


if __name__ == "__main__":
    for name, wf in [("family-pension.json", full()), ("baseline.json", baseline())]:
        with open(os.path.join(HERE, name), "w") as fh:
            json.dump(wf, fh, indent=2, ensure_ascii=False)
        print(name, len(wf["blocks"]), "blocks")
