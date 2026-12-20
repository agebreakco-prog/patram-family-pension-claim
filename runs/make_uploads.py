#!/usr/bin/env python3
"""Prepare Playground upload files from docs/.

runs/upload/<case>_<doc>.png                -> full workflow (add the files to each Document in case order;
                                               batch mode pairs the four Documents by index)
runs/baseline_upload_grid/<case>_bundle.png -> baseline (one 2x2 contact sheet per claim)
runs/upload_deep/<case>_<doc>.png           -> deep-read workflow (D01-D04: death_cert, ppo, statement)
"""
import os
import shutil

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = ["claim_form", "death_cert", "ppo", "passbook"]
up, grid = os.path.join(ROOT, "runs", "upload"), os.path.join(ROOT, "runs", "baseline_upload_grid")
os.makedirs(up, exist_ok=True)
os.makedirs(grid, exist_ok=True)
deep = os.path.join(ROOT, "runs", "upload_deep")
os.makedirs(deep, exist_ok=True)
for case in sorted(os.listdir(os.path.join(ROOT, "docs"))):
    if case.startswith("D"):
        for d in ["death_cert", "ppo", "statement"]:
            shutil.copy(os.path.join(ROOT, "docs", case, d + ".png"), os.path.join(deep, f"{case}_{d}.png"))
        continue
    pages = []
    for d in DOCS:
        src = os.path.join(ROOT, "docs", case, d + ".png")
        shutil.copy(src, os.path.join(up, f"{case}_{d}.png"))
        pages.append(Image.open(src).convert("RGB"))
    W, H = 1240, 1754
    g = Image.new("RGB", (W * 2, H * 2), (255, 255, 255))
    for k, im in enumerate(pages):
        im.thumbnail((W, H))
        g.paste(im, ((k % 2) * W, (k // 2) * H))
    g.save(os.path.join(grid, f"{case}_bundle.png"), optimize=True)
print("done")
