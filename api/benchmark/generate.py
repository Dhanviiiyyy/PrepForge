# api/benchmark/generate.py
"""
Writes the synthetic benchmark set to benchmark/data/:
    resume_XX.pdf          the rendered resume
    resume_XX.json         ground truth in the ExtractedResume shape
    manifest.json          layout and case notes for every resume

Usage (from api/):
    python -m benchmark.generate [--n 20] [--seed 2026]

Needs reportlab (requirements-dev.txt). The generated files are committed, so
running the benchmark itself does not need reportlab.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from benchmark.layouts import render
from benchmark.synth import make_people

DATA_DIR = Path(__file__).parent / "data"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--seed", type=int, default=2026)
    args = ap.parse_args()

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    manifest = []
    for p in make_people(args.n, args.seed):
        render(p, str(DATA_DIR / f"{p.rid}.pdf"))
        (DATA_DIR / f"{p.rid}.json").write_text(json.dumps(p.truth(), indent=2) + "\n")
        manifest.append({"id": p.rid, "layout": p.layout, "cases": p.notes})
    (DATA_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Wrote {len(manifest)} resumes to {DATA_DIR}")


if __name__ == "__main__":
    main()
