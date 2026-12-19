#!/usr/bin/env python3
"""WRITEUP.md -> WRITEUP.html (print-ready A4). Print to PDF with headless Chrome."""
import html, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
md = open(os.path.join(HERE, "WRITEUP.md")).read().splitlines()


def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<!\w)\*(.+?)\*(?!\w)", r"<i>\1</i>", s)
    s = re.sub(r"`(.+?)`", r"<code>\1</code>", s)
    return s


out, i, mode = [], 0, None
while i < len(md):
    ln = md[i]
    if ln.startswith("# "): out.append(f"<h1>{inline(ln[2:])}</h1>")
    elif ln.startswith("## "): out.append(f"<h2>{inline(ln[3:])}</h2>")
    elif ln.startswith("|"):
        rows = []
        while i < len(md) and md[i].startswith("|"):
            rows.append([c.strip() for c in md[i].strip("|").split("|")]); i += 1
        t = "<table>" + "<tr>" + "".join(f"<th>{inline(c)}</th>" for c in rows[0]) + "</tr>"
        for r in rows[2:]:
            t += "<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>"
        out.append(t + "</table>"); continue
    elif re.match(r"^(\d+\.|-) ", ln):
        tag = "ol" if ln[0].isdigit() else "ul"
        items = []
        while i < len(md) and re.match(r"^(\d+\.|-) ", md[i]):
            items.append(re.sub(r"^(\d+\.|-) ", "", md[i])); i += 1
        out.append(f"<{tag}>" + "".join(f"<li>{inline(x)}</li>" for x in items) + f"</{tag}>"); continue
    elif ln.strip(): out.append(f"<p>{inline(ln)}</p>")
    i += 1
css = """@page{size:A4;margin:13mm 14mm}body{font-family:'Segoe UI',Arial,sans-serif;font-size:9.6pt;line-height:1.32;color:#1b1f27}
h1{font-size:15pt;margin:0 0 3pt;color:#3f5428}h2{font-size:11pt;margin:8pt 0 2pt;color:#3f5428}p{margin:2pt 0 4pt}
ul,ol{margin:2pt 0 4pt 14pt;padding:0}li{margin:1pt 0}code{font-family:Consolas,monospace;font-size:8.8pt;background:#f1efe8;padding:0 2px}
table{border-collapse:collapse;margin:3pt 0 5pt}th,td{border:1px solid #cfcabd;padding:2pt 7pt;text-align:left}th{background:#f1efe8}"""
open(os.path.join(HERE, "WRITEUP.html"), "w").write(f"<!doctype html><html><head><meta charset='utf-8'><title>Family pension claim on autopilot</title><style>{css}</style></head><body>{''.join(out)}</body></html>")
print("ok")
