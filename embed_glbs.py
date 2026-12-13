#!/usr/bin/env python3
"""Embed rider1.glb + kumo.glb (base64) into index_template.html -> index.html.

Usage:
    python3 embed_glbs.py [--template PATH] [--rider PATH] [--kumo PATH] [--out PATH]

Defaults are all in this script's directory. Warns if the final file
exceeds 12 MB. Exits non-zero with a clear message if anything is missing.
"""
import argparse
import base64
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
WARN_BYTES = 12 * 1024 * 1024


def read_glb(path, label):
    if not os.path.isfile(path):
        sys.exit(f"ERROR: {label} GLB not found: {path}")
    with open(path, "rb") as fh:
        data = fh.read()
    if len(data) < 12 or data[:4] != b"glTF":
        sys.exit(f"ERROR: {label} file is not a binary glTF (.glb): {path}")
    return data


def fmt(n):
    return f"{n:,} bytes ({n / 1024 / 1024:.2f} MB)"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--template", default=os.path.join(HERE, "index_template.html"))
    ap.add_argument("--rider", default=os.path.join(HERE, "rider1.glb"))
    ap.add_argument("--kumo", default=os.path.join(HERE, "kumo.glb"))
    ap.add_argument("--out", default=os.path.join(HERE, "index.html"))
    args = ap.parse_args()

    if not os.path.isfile(args.template):
        sys.exit(f"ERROR: template not found: {args.template}")
    with open(args.template, "r", encoding="utf-8") as fh:
        html = fh.read()

    for placeholder in ("__RIDER_GLB_B64__", "__KUMO_GLB_B64__"):
        if placeholder not in html:
            sys.exit(f"ERROR: placeholder {placeholder} missing from {args.template}")

    rider = read_glb(args.rider, "Rider 1")
    kumo = read_glb(args.kumo, "Kumo-Otoko")

    html = html.replace("__RIDER_GLB_B64__", base64.b64encode(rider).decode("ascii"))
    html = html.replace("__KUMO_GLB_B64__", base64.b64encode(kumo).decode("ascii"))

    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(html)

    final = os.path.getsize(args.out)
    print(f"template : {args.template} ({fmt(os.path.getsize(args.template))})")
    print(f"rider1   : {args.rider} ({fmt(len(rider))})")
    print(f"kumo     : {args.kumo} ({fmt(len(kumo))})")
    print(f"output   : {args.out} ({fmt(final)})")
    if final > WARN_BYTES:
        print(f"WARNING: final index.html exceeds 12 MB ({fmt(final)}). "
              "Consider decimating geometry / shrinking textures in the GLBs.")
    else:
        print("OK: within 12 MB budget.")


if __name__ == "__main__":
    main()
