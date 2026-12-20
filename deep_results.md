# Deep-read results (D01-D04): Patram beyond plain OCR

Workflow `workflow/deep-read.json` (Playground, 2026-12-20). Expected outcomes and every ground-truth value were written in `make_deep.py` / `tests/deep_truth.json` before any run. Raw downloads: `runs/raw/deep_*.json`. Rebuild: `python3 runs/score_deep.py`.

| Case | What is hard | Expected | Workflow | Rules that held it | Chat: pension paid after death? | Chat: OCR 3.0 masked table |
|---|---|---|---|---|---|---|
| D01 | 3-row family table; transaction table | APPROVE | APPROVE (OK) | - | `CANNOT TELL` (wrong) | OK |
| D02 | certificate only in Hindi, Devanagari digits | APPROVE | REVIEW (MISS) | Statement table: last_pension_credit_date is before Death certificate, any script: date_of_death | `AFTER DEATH: 01/09/2026, 01/10/2026, 01/11/2026 / TOTAL: 82500` (wrong) | OK |
| D03 | 2 credits after death; tilted phone photo; smudged reg. no. | REVIEW | REVIEW (OK) | Statement table: last_pension_credit_date is before Death certificate, any script: date_of_death | `AFTER DEATH: 01/12/2026 / TOTAL: 96000` (wrong) | OK |
| D04 | handwritten, skewed, faded; nominee is row 2; holder is the son | REVIEW | REVIEW (OK) | Statement table: account_holder is the same name as PPO family table: nominee_name | `AFTER DEATH: 01/08/2026 / TOTAL: 36500` (wrong) | OK |

- **Decisions:** 3/4 correct.
- **Fields read correctly:** 50/51 (names, dates incl. Devanagari digits converted, codes, money; transliteration counted).
- **Table cells read correctly:** 66/66 (family table + pension-credit rows, cell by cell).
- **Abstention probes:** 5/5 left empty as they should be (cause of death is never printed; D03's registration no. is smudged).
- **Chat with earlier findings (pension paid after death):** 0/4 correct.
- **OCR 3.0 prompt (only the table, as JSON, hide dates of birth):** 4/4 correct and masked.

## Way around the one misread: transcribe in Patram, convert digits in code

D02 through the **Parse** solution with an OCR 3.0 instruction (*keep Hindi in Devanagari ... copy every number exactly as printed*, JSON): all 7 fields came back exactly as printed, date of death `०२-११-२०२६`. A 10-character digit map in code turns it into `02-11-2026` (matches the truth `02-11-2026`). With that value the D02 rules all pass (last pension credit 01-11-2026 is before 02-11-2026), so D02 would be APPROVE: 4/4. This last step is recomputed offline from the recorded Parse output, not a new Playground run; the Playground Check block has no digit-conversion operator, so the submitted deep-read workflow keeps the safe behaviour (hold for a person).

## What the runs say about using Patram

- **Reading is the strong part.** Typed, handwritten-style, skewed and faded, tilted phone photo, Hindi-only: every name, code, amount and table cell was read right; the only miss is the year written in Devanagari digits when Extract was asked to *convert* it.
- **Abstention works at field level.** On D03 only the smudged registration number came back null; the rest of the page was read. `cause_of_death` (never printed) stayed null on all four.
- **Tables:** the nominee is taken from the row marked *Yes* (row 2 on D04, where the spouse died earlier), not the first row. The pension-credit rows add up to the printed page total on all four (an arithmetic check of the table read, done by the Check block).
- **OCR 3.0 prompt:** *only the family table, as JSON, leave out dates of birth* gave clean, masked JSON on 4/4 pages: an audit copy without birth dates.
- **Chat is not a calculator.** Asked to compare the credit dates with the date of death it read earlier, Patram got 0/4 (v1 prompt: abstained although the date was given; v2 prompt: wrong rows). The Check rule doing the same comparison in code was right on all four given Patram's reads. So in this workflow Patram reads and code compares; Chat answers are kept as notes, never as the decision.

## Every mismatch

- **D01** (`deep_try2_D01.json`): none
- **D02** (`deep_b2_D02-D04.json`): e1.deceased_name_english: transliterated as 'Abdul Rahim Sheikh' (printed name romanises as 'Abdul Rahim Shaikh'; counted as correct, 85% rule); e1.date_of_death: want '02-11-2026', got '02/11/2024'
- **D03** (`deep_b2_D02-D04.json`): none
- **D04** (`deep_b3_D04.json`): none
