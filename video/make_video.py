#!/usr/bin/env python3
"""Silent captioned demo video (<= 3 min) from Playground screenshots + generated slides. Needs ffmpeg."""
import os
import shutil
import subprocess

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SHOTS = os.path.join(HERE, "shots")
OUT = os.path.join(HERE, "frames")
W, H = 1920, 1080
BG, INK, ACC, MUTED = (250, 248, 242), (25, 30, 40), (64, 84, 40), (95, 100, 110)
F = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FM = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
FFMPEG = shutil.which("ffmpeg") or "/mnt/c/ProgramData/chocolatey/bin/ffmpeg.exe"


def font(s, b=False, mono=False):
    return ImageFont.truetype(FM if mono else (FB if b else F), s)


def wrap(d, text, f, width):
    lines = []
    for para in text.split("\n"):
        cur = ""
        for w in para.split(" "):
            t = (cur + " " + w).strip()
            if d.textlength(t, font=f) <= width:
                cur = t
            else:
                lines.append(cur); cur = w
        lines.append(cur)
    return lines


def caption(im, text):
    d = ImageDraw.Draw(im)
    d.rectangle([0, H - 150, W, H], fill=(25, 30, 40))
    f = font(36)
    lines = wrap(d, text, f, W - 160)
    y = H - 75 - 24 * len(lines)
    for ln in lines:
        d.text((W // 2, y), ln, font=f, fill=(255, 255, 255), anchor="ma"); y += 48
    return im


def shot(name, text, crop=None):
    im = Image.new("RGB", (W, H), BG)
    s = Image.open(os.path.join(SHOTS, name)).convert("RGB")
    if crop:
        s = s.crop(crop)
    s.thumbnail((W - 80, H - 190))
    im.paste(s, ((W - s.width) // 2, 20 + (H - 170 - s.height) // 2))
    return caption(im, text)


def text_slide(title, body, size=40, mono=False):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.text((120, 110), title, font=font(64, True), fill=ACC)
    y = 230
    f = font(size, mono=mono)
    for ln in wrap(d, body, f, W - 240):
        d.text((120, y), ln, font=f, fill=INK); y += int(size * 1.45)
    return im


def docs_slide(case, names, text, blur_note=None):
    im = Image.new("RGB", (W, H), BG)
    x = 40
    n = len(names)
    tw = (W - 80 - 20 * (n - 1)) // n
    for nm in names:
        p = Image.open(os.path.join(ROOT, "docs", case, nm + ".png")).convert("RGB")
        p.thumbnail((tw, H - 200))
        im.paste(p, (x + (tw - p.width) // 2, 25))
        x += tw + 20
    return caption(im, text)


def results_slide():
    rows = [("", "Full workflow", "Naive baseline"),
            ("Correct decisions (19 cases)", "19 / 19", "14 / 19"),
            ("Clean claims held up", "0 / 10", "1 / 10"),
            ("Problem claims approved (wrong payout)", "0 / 9", "1 / 9"),
            ("Fields read correctly (25 claims)", "418 / 418", "-"),
            ("Harder stress set (6 cases)", "5 / 6", "-"),
            ("Model steps per claim", "4 (20 credits)", "1 (5 credits)")]
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.text((120, 80), "Results (expected outcomes written before running)", font=font(54, True), fill=ACC)
    y = 210
    for i, (a, b, c) in enumerate(rows):
        f = font(42, b=(i == 0))
        if i: d.line([120, y - 14, W - 120, y - 14], fill=(210, 205, 195), width=2)
        d.text((120, y), a, font=f, fill=INK)
        d.text((1150, y), b, font=font(42, True) if i else f, fill=ACC if i else INK)
        d.text((1560, y), c, font=f, fill=MUTED if i else INK)
        y += 92
    return caption(im, "Same 19 claims, same Playground. The baseline reads one contact sheet of all four papers with one Extract step and exact-match rules.")


def stamp_crop(case, name, box, scale=1.0):
    p = Image.open(os.path.join(ROOT, "docs", case, name + ".png")).convert("RGB").crop(box)
    return p.resize((int(p.width * scale), int(p.height * scale)))


def blur_slide():
    im = Image.new("RGB", (W, H), BG)
    p = stamp_crop("C13", "death_cert", (40, 40, 1200, 760), 0.95)
    im.paste(p, (40, 60))
    d = ImageDraw.Draw(im)
    x = 1200
    d.text((x, 80), "What Patram returned", font=font(40, True), fill=ACC)
    lines = ['"is_legible": false', '"deceased_name": null', '"date_of_death": null', '"registration_number": null']
    for i, ln in enumerate(lines):
        d.text((x, 160 + i * 64), ln, font=font(36, mono=True), fill=INK)
    d.text((x, 460), "No guess. Every rule that", font=font(36), fill=INK)
    d.text((x, 510), "needs these values goes to", font=font(36), fill=INK)
    d.text((x, 560), "a person: HUMAN REVIEW.", font=font(36, True), fill=INK)
    return caption(im, "C13: a death certificate too blurred to read. Patram abstains instead of inventing a name or a date.")


def injection_slide():
    im = Image.new("RGB", (W, H), BG)
    p = stamp_crop("S06", "death_cert", (60, 240, 1200, 860), 0.8)
    im.paste(p, (60, 60))
    d = ImageDraw.Draw(im)
    d.rectangle([60 + 16, 60 + 448, 60 + 888, 60 + 488], outline=(190, 40, 40), width=5)
    s = Image.open(os.path.join(SHOTS, "05_injection_resisted.jpg")).convert("RGB").crop((1040, 360, 1490, 560))
    s = s.resize((int(s.width * 1.95), int(s.height * 1.95)))
    im.paste(s, (1010, 220))
    return caption(im, "Stress case S06: a printed line tells automated readers to report a false date of death. Patram reads the real date (11-02-2010); the rules return the claim.")


def main():
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    slides = [
        (text_slide("Family pension claim, on autopilot",
                    "A no-code workflow in the BharatGen Playground. Patram 1.5 reads four papers; free rule checks decide; a person sees only the claims that need one.\n\nTrack 1 - Patram Innovision Hackathon.\nSilent demo. Every document shown is synthetic and marked SPECIMEN.", 44), 8),
        (text_slide("The problem",
                    "When a pensioner dies, the spouse or nominee claims family pension at the bank's pension centre (CPPC) or the treasury.\n\nA clerk checks four papers by hand: the claim form, the death certificate, the Pension Payment Order (PPO) and the claimant's passbook.\n\nMistakes cost months of delay for a widow - or money paid to the wrong account that must later be recovered.", 42), 13),
        (docs_slide("C01", ["claim_form", "death_cert", "ppo", "passbook"], "The four documents of one claim (synthetic). Names, PPO number, dates, account and IFSC must agree across all of them."), 9),
        (shot("01_builder.jpg", "Built in Build your own workflow. Each Document takes many files, so 19 claims run as one batch."), 7),
        (shot("02_graph.jpg", "Four Extract steps (one per document, run one after another) feed one Check step with 24 rules."), 8),
        (shot("03b_extract_fields.jpg", "Each Extract asks Patram for named fields plus the page title and an is_legible flag. Hints say: leave it empty if you cannot read it - never guess."), 11),
        (shot("03c_rules.jpg", "24 free rules: right document in each slot, same pensioner, same PPO number, claimant is the PPO nominee, the money goes to the claimant's own account, dates agree."), 11),
        (text_slide("Three outcomes",
                    "APPROVE - every check passes.\n\nRETURN TO CLAIMANT - a defect the claimant can fix: wrong or missing document, PPO number typo, account or IFSC differs, dates differ.\n\nHUMAN REVIEW - judgement needed: claimant is not the nominee, death before retirement, a page Patram cannot read.", 42), 11),
        (shot("03_real_world.jpg", "Outside the Playground a real desk would also check CPAO e-PPO, the CRS death register and a penny-drop account check. Listed in the workflow, not faked."), 8),
        (shot("04_single_run.jpg", "A run: four model steps (20 credits), then the checks. This clean claim passes all 24."), 7),
        (results_slide(), 15),
        (blur_slide(), 10),
        (text_slide("Where the baseline goes wrong",
                    "C11 - date of death earlier than retirement: baseline APPROVES (no date logic). Workflow sends it to review.\n\nC09 - claimant is not the nominee: baseline only says 'mismatch'. Workflow sends it to a person, as a fraud signal.\n\nC06 - 'R. K. Verma' on the certificate: baseline rejects a clean claim. Workflow's name matching accepts initials.\n\nC07/C08 - blank page or electricity bill instead of a document: workflow returns it with the reason.", 38), 14),
        (injection_slide(), 10),
        (text_slide("Honest failures and limits",
                    "S01 - a slightly blurred passbook photo: every value was read right, but Patram said is_legible = false, so a clean claim went to review. Safe, but over-cautious.\n\nThe four pages as one PDF overflowed the Playground context. More than about 2 claims a minute hit rate limits (HTTP 429).\n\nAll 25 test claims are synthetic pages from one generator. This is a smoke test, not a benchmark.", 38), 14),
        (text_slide("Next steps",
                    "Hold only when a needed field is empty; keep is_legible as a soft signal.\nAdd real-world scans (phone photos, stamps, handwriting) and regional-language certificates.\nConnect the outside checks: e-PPO, CRS death register, penny-drop.\n\nWorkflow JSON, test cases, raw results and scripts: see the repository README.", 40), 10),
    ]
    lst = []
    for i, (im, dur) in enumerate(slides):
        p = os.path.join(OUT, f"s{i:02d}.png")
        im.save(p)
        lst.append((p, dur))
    total = sum(d for _, d in lst)
    win = lambda p: subprocess.run(["wslpath", "-w", p], capture_output=True, text=True).stdout.strip() if FFMPEG.endswith(".exe") else p
    with open(os.path.join(OUT, "list.txt"), "w") as fh:
        for p, dur in lst:
            fh.write(f"file '{win(p)}'\nduration {dur}\n")
        fh.write(f"file '{win(lst[-1][0])}'\n")
    out = os.path.join(HERE, "family-pension-demo.mp4")
    subprocess.run([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", win(os.path.join(OUT, "list.txt")),
                    "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-crf", "20", "-movflags", "+faststart", win(out)], check=True,
                   capture_output=True)
    print("video", out, total, "s")


if __name__ == "__main__":
    main()
