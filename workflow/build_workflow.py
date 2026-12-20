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


# Indic digits, converted in code (not by the model). Patram copies the date exactly as printed (०२-११-२०२६ or 02-11-2026);
# these Check-block formulas read it character by character with mid(), map each of 0-9 and ०-९ to its value with in()/if(),
# and build the day number that the date rules compare. Anything else (a stray letter, a wrong length or separator) gives no
# value, so the rule is marked for human review instead of guessing.
DEV_DIGITS = "\u0966\u0967\u0968\u0969\u096a\u096b\u096c\u096d\u096e\u096f"


def calc_digit(src, pos):
    c = f"mid({src}, {pos}, 1)"
    expr = '"?"'
    for d in range(9, -1, -1):
        expr = f'if(in({c}, "{d}", "{DEV_DIGITS[d]}"), {d}, {expr})'
    return expr


def calc_number(src, positions):
    n = len(positions)
    return " + ".join(calc_digit(src, p) + (f" * {10 ** (n - 1 - i)}" if n - 1 - i else "") for i, p in enumerate(positions))


def date_from_digits(src, prefix, block="c1"):
    """keyed calc rules for a DD-MM-YYYY date copied as printed: day, month, year (range-checked; the year step also checks
    the length and the two separators), then the day number (days since 1970-01-01, as the Check block stores dates)."""
    k = lambda s: f"{block}.{prefix}_{s}"
    sep = lambda p: f'if(in(mid({src}, {p}, 1), "-", "/", "."), 1, "?")'
    shape = f'if(len({src}) == 10, 1, "?") * {sep(3)} * {sep(6)}'
    ya = f"({k('year')} - if({k('month')} <= 2, 1, 0))"
    era = f"floor({ya} / 400)"
    yoe = f"({ya} - {era} * 400)"
    mp = f"if({k('month')} > 2, {k('month')} - 3, {k('month')} + 9)"
    day_number = (f"{era} * 146097 + {yoe} * 365 + floor({yoe} / 4) - floor({yoe} / 100) "
                  f"+ floor((153 * {mp} + 2) / 5) + {k('day')} - 1 - 719468")
    return {"day": calc_number(src, [1, 2]), "month": calc_number(src, [4, 5]),
            "year": f"({calc_number(src, [7, 8, 9, 10])}) * {shape}", "date": day_number}


def calc_rule(key, calc, op, severity, label, value="", value2="", other=""):
    r = rule("", op, severity, value=value, value2=value2, other=other, label=label)
    del r["field"]
    r.update({"calc": calc, "key": key})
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


def deep():
    """Deep-read companion workflow (D01-D04): bilingual transliteration, table parsing, field-level abstention,
    cross-document reasoning in Chat (with what earlier blocks found) and an OCR 3.0 style prompt (which part, format, what to hide)."""
    blocks = [
        doc("d1", "Death certificate", "death certificate of the pensioner (may be in Hindi)", []),
        doc("d2", "Pension Payment Order", "Pension Payment Order (PPO) with the family details table", ["d1"]),
        doc("d3", "Passbook statement", "passbook page with the list of transactions", ["d2"]),
        extract("e1", "Death certificate, any script", "d1", [
            f("document_title_english", "str", "the page title, translated into English if it is printed in Hindi. Empty if the page is blank."),
            f("name_as_printed", "str", "Name of the deceased exactly as printed, in the script printed (Devanagari or Latin)" + ABSTAIN),
            f("deceased_name_english", "str", "Name of the deceased in Latin letters; if it is printed only in Devanagari, transliterate it (e.g. \u0930\u092e\u0947\u0936 -> Ramesh)" + ABSTAIN),
            f("date_of_death", "date", "Date of death as DD-MM-YYYY; convert Devanagari digits to 0-9 (the model's own conversion, kept only as a note)" + ABSTAIN),
            f("date_of_death_as_printed", "str", "Date of death copied exactly as printed, character by character: keep Devanagari digits (\u0966-\u096f) as Devanagari and 0-9 as 0-9, keep the separators, do not convert or reorder anything" + ABSTAIN),
            f("registration_number", "code", "Registration number exactly as printed; empty if any part is covered or smudged" + ABSTAIN),
            f("cause_of_death", "str", "Cause of death, only if it is printed on this page; otherwise empty" + ABSTAIN),
        ]),
        dict(extract("e2", "PPO family table", "d2", prev="e1", fields=[
            f("ppo_number", "code", "PPO number exactly as printed, with the slashes" + ABSTAIN),
            f("pensioner_name", "str", "Name of pensioner" + ABSTAIN),
            f("retirement_date", "date", "Date of retirement" + ABSTAIN),
            f("nominee_name", "str", "From the family details table: the name in the row whose 'Family pension nominee' column says Yes (not simply the first row)" + ABSTAIN),
            f("nominee_relation", "str", "Relationship in that same row" + ABSTAIN),
        ]), tables=[{"key": "family", "hint": "Part III family details table, one item per row",
                     "columns": [f("name", "str", ""), f("relationship", "str", ""), f("date_of_birth", "date", ""),
                                 f("nominee", "str", "Yes or No, as printed"), f("remarks", "str", "empty if blank")]}]),
        dict(extract("e3", "Statement table", "d3", prev="e2", fields=[
            f("account_holder", "str", "Account holder name" + ABSTAIN),
            f("account_number", "code", "Account number, digits only" + ABSTAIN),
            f("total_pension_credited", "money", "the 'Total pension credited on this page' amount printed below the table" + ABSTAIN),
            f("last_pension_credit_date", "date", "date of the last row whose description starts with PENSION" + ABSTAIN),
        ]), tables=[{"key": "pension_credits", "hint": "only the rows whose description starts with PENSION",
                     "columns": [f("date", "date", ""), f("amount", "money", "the Credit column")]}]),
        {"id": "q1", "type": "ask", "title": "Pension paid after death?", "doc": "d3", "pages": {"mode": "first", "list": ""},
         "prompt": ("The date of death is the date_of_death value in 'What has been found so far' above (written DD/MM/YYYY). "
                    "Look at the rows on this page whose description starts with PENSION. Write the date of every such row that is "
                    "later than the date of death, then add up their credit amounts. Reply on one line: AFTER DEATH: <dates, or none> "
                    "| TOTAL: <rupees, 0 if none>. Only if date_of_death above is null, reply CANNOT TELL."),
         "useEarlier": True, "when": None, "after": ["e3"], "onError": {"mode": "stop", "retries": 2}},
        {"id": "q2", "type": "ask", "title": "Family table, masked (OCR 3.0 prompt)", "doc": "d2", "pages": {"mode": "first", "list": ""},
         "prompt": ("Read only the family details table (Part III). Return it as a JSON array of objects with keys name, "
                    "relationship, nominee. Leave out the dates of birth and everything outside the table. Do not add any other text."),
         "useEarlier": False, "when": None, "after": ["q1"], "onError": {"mode": "stop", "retries": 2}},
    ]
    _n[0] = 0
    rules = [
        rule("e1.document_title_english", "contains", "fail", value="death certificate"),
        rule("e1.deceased_name_english", "name_match", "flag", other="e2.pensioner_name"),
    ]
    dd = date_from_digits("e1.date_of_death_as_printed", "death")
    rules += [
        calc_rule("death_day", dd["day"], "between", "flag", "Day of death, digits converted in code", value="1", value2="31"),
        calc_rule("death_month", dd["month"], "between", "flag", "Month of death, digits converted in code", value="1", value2="12"),
        calc_rule("death_year", dd["year"], "between", "flag", "Year of death, digits converted in code", value="1900", value2="2100"),
        calc_rule("death_date", dd["date"], "after", "flag", "Date of death (converted in code) is after retirement", other="e2.retirement_date"),
        rule("c1.death_date", "before", "flag", label="Date of death is not in the future"),
        rule("e2.nominee_name", "present", "flag"),
        rule("e3.account_holder", "name_match", "flag", other="e2.nominee_name", label="Account holder is the PPO nominee"),
        rule("e3.last_pension_credit_date", "before", "flag", other="c1.death_date", label="No pension credited after death"),
        rule("e3.pension_credits[*].amount", "sum_of", "flag", other="e3.total_pension_credited", label="Table read adds up to the printed total"),
    ]
    blocks.append({"id": "c1", "title": "Deep-read checks", "after": ["e1", "e2", "e3", "q2"], "type": "check", "rules": rules, "when": None})
    return {"id": "fampendeep", "name": "Family pension - deep read", "blocks": blocks, "version": 2,
            "real": ["Recover pension credited after the date of death from the account before the family pension starts"]}


if __name__ == "__main__":
    for name, wf in [("family-pension.json", full()), ("baseline.json", baseline()), ("deep-read.json", deep())]:
        with open(os.path.join(HERE, name), "w") as fh:
            json.dump(wf, fh, indent=2, ensure_ascii=False)
        print(name, len(wf["blocks"]), "blocks")
