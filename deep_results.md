# Deep-read results (D01-D04): Patram beyond plain OCR

Workflow `workflow/deep-read.json` (Playground, 2026-12-20). Expected outcomes and every ground-truth value were written in `make_deep.py` / `tests/deep_truth.json` before any run. Raw downloads: `runs/raw/deep_*.json`. Rebuild: `python3 runs/score_deep.py`. D02 is from the current workflow (digits converted in code); D01, D03 and D04 were run with the version before it, whose date rules used Extract's own converted date (their dates are printed in 0-9, which the new steps convert to the same values; not re-run, to save credits).

| Case | What is hard | Expected | Workflow | Rules that held it | Chat: pension paid after death? | Chat: OCR 3.0 masked table |
|---|---|---|---|---|---|---|
| D01 | 3-row family table; transaction table | APPROVE | APPROVE (OK) | - | `CANNOT TELL` (wrong) | OK |
| D02 | certificate only in Hindi, Devanagari digits | APPROVE | REVIEW (MISS) | Statement table: last_pension_credit_date is before c1.death_date | `AFTER DEATH: 01/09/2026, 01/10/2026, 01/11/2026 / TOTAL: 82500` (wrong) | OK |
| D03 | 2 credits after death; tilted phone photo; smudged reg. no. | REVIEW | REVIEW (OK) | Statement table: last_pension_credit_date is before Death certificate, any script: date_of_death | `AFTER DEATH: 01/12/2026 / TOTAL: 96000` (wrong) | OK |
| D04 | handwritten, skewed, faded; nominee is row 2; holder is the son | REVIEW | REVIEW (OK) | Statement table: account_holder is the same name as PPO family table: nominee_name | `AFTER DEATH: 01/08/2026 / TOTAL: 36500` (wrong) | OK |

- **Decisions:** 3/4 correct.
- **Fields read correctly:** 50/51 (names, dates incl. Devanagari digits, codes, money; transliteration counted).
- **Table cells read correctly:** 66/66 (family table + pension-credit rows, cell by cell).
- **Abstention probes:** 5/5 left empty as they should be (cause of death is never printed; D03's registration no. is smudged).
- **Chat with earlier findings (pension paid after death):** 0/4 correct.
- **OCR 3.0 prompt (only the table, as JSON, hide dates of birth):** 4/4 correct and masked.

## The one misread (D02): digits converted in code inside the workflow

**Built into the workflow (2026-12-20, re-run in the Playground on D02, `runs/raw/deep_fix_D02.json`).** Extract now also returns `date_of_death_as_printed` (*copy it character by character, keep Devanagari digits*), and four Check-block formula steps convert it in code: `mid()` takes each character, `in()`/`if()` map 0-9 and ०-९ to their values, day/month/year are range-checked (the year step also checks the length and both separators), and the day number is built from them; the date rules then compare that number. Anything that is not a digit gives no value, so the claim goes to a person instead of a guessed date. `tests/test_digit_calc.py` runs the same formulas offline on 3,390 dates (both scripts, three separators): 0 wrong, 7/7 malformed inputs refused.

**Real run result:** the code conversion worked end to end (`०२-११-२०२५` -> day 2, month 11, year 2025), but Extract copied the last digit of the year as `५` (5) where the page prints ६ (6). Its own converted date in the same run was `02/11/2024`. So the earlier miss is a **reading** error of the Devanagari ६ in Extract (2024 then 2025), not only a conversion error. D02 is still **REVIEW** (safe: last pension credit 01/11/2026 looks later than the converted death date, so it is held for a person, not approved).

**The reader that gets it right:** the **Parse** solution with an OCR 3.0 instruction (*keep Hindi in Devanagari ... copy every number exactly as printed*) read the same page's date as `०२-११-२०२६`; the same digit map gives `02-11-2026` (matches the truth `02-11-2026`), and with it every D02 rule passes (APPROVE, 4/4). The workflow's Parse block has no instruction box, so this read cannot yet feed the Check block inside one workflow; next step: a Parse-with-instructions step whose fields the Check block can use, or a second read of the date that must agree.

## What the runs say about using Patram

- **Reading is the strong part.** Typed, handwritten-style, skewed and faded, tilted phone photo, Hindi-only: every name, code, amount and table cell was read right; the only miss is the Devanagari digit ६ (6) in D02's year, misread by Extract in both runs (as 4, then as 5).
- **Abstention works at field level.** On D03 only the smudged registration number came back null; the rest of the page was read. `cause_of_death` (never printed) stayed null on all four.
- **Tables:** the nominee is taken from the row marked *Yes* (row 2 on D04, where the spouse died earlier), not the first row. The pension-credit rows add up to the printed page total on all four (an arithmetic check of the table read, done by the Check block).
- **OCR 3.0 prompt:** *only the family table, as JSON, leave out dates of birth* gave clean, masked JSON on 4/4 pages: an audit copy without birth dates.
- **Chat is not a calculator.** Asked to compare the credit dates with the date of death it read earlier, Patram got 0/4 (v1 prompt: abstained although the date was given; v2 prompt: wrong rows). The Check rule doing the same comparison in code was right on all four given Patram's reads. So in this workflow Patram reads and code compares; Chat answers are kept as notes, never as the decision.

## Every mismatch

- **D01** (`deep_try2_D01.json`): none
- **D02** (`deep_fix_D02.json`): e1.deceased_name_english: transliterated as 'Abdul Rahim Sheikh' (printed name romanises as 'Abdul Rahim Shaikh'; counted as correct, 85% rule); e1.date_of_death: want '02-11-2026', got '02/11/2024'
- **D03** (`deep_b2_D02-D04.json`): none
- **D04** (`deep_b3_D04.json`): none
