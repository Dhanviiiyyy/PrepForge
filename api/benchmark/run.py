# api/benchmark/run.py
"""
Runs PrepForge's real extraction pipeline (pypdf -> Gemini via Instructor) on
the synthetic benchmark set and scores it against ground truth.

Usage (from api/, with GEMINI_API_KEY in api/.env):
    python -m benchmark.run                  # full run
    python -m benchmark.run --limit 5        # quick check
    python -m benchmark.run --parse-only     # PDF parsing stage only, no API calls

Writes benchmark/results/latest.json and benchmark/results/latest.md.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import statistics
import time
from pathlib import Path

from benchmark.scoring import LIST_FIELDS, aggregate, score_resume, text_coverage

ROOT = Path(__file__).parent
DATA = ROOT / "data"
RESULTS = ROOT / "results"

LABELS = {
    "skills": "Skills",
    "education": "Education entries",
    "projects": "Projects",
    "project_tech": "Project technologies",
    "experience": "Experience",
    "positions": "Positions of responsibility",
}


def load_set(limit: int | None):
    manifest = json.loads((DATA / "manifest.json").read_text())
    if limit:
        manifest = manifest[:limit]
    for m in manifest:
        yield m, (DATA / f"{m['id']}.pdf").read_bytes(), json.loads((DATA / f"{m['id']}.json").read_text())


def pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def to_markdown(summary: dict, per_layout: dict, latencies: list[float], failures: int,
                coverage: float, model: str) -> str:
    lines = [f"# Extraction benchmark ({summary['resumes']} synthetic resumes, {model})", ""]
    lines += [f"- PDF text coverage (pypdf): **{pct(coverage)}** of ground-truth strings found",
              f"- Failed extractions: **{failures}**"]
    if latencies:
        lines.append(f"- Latency per resume: median **{statistics.median(latencies):.1f} s**, "
                     f"max {max(latencies):.1f} s")
    if "name_accuracy" in summary:
        lines.append(f"- Name / email / phone accuracy: {pct(summary['name_accuracy'])} / "
                     f"{pct(summary['email_accuracy'])} / {pct(summary['phone_accuracy'])}")
        lines.append(f"- Resumes with every project found and none invented: "
                     f"**{pct(summary['all_projects_exact'])}**")
        lines.append(f"- Items filed in the wrong section (club role as job, or job as club role): "
                     f"**{summary['misfiled_items']}**")
        lines += ["", "| Field | Precision | Recall | F1 |", "|---|---|---|---|"]
        for f in LIST_FIELDS:
            s = summary[f]
            lines.append(f"| {LABELS[f]} | {pct(s['precision'])} | {pct(s['recall'])} | {pct(s['f1'])} |")
        lines += ["", "| Layout | Resumes | Project F1 | Skills F1 | Experience F1 |", "|---|---|---|---|---|"]
        for layout, s in per_layout.items():
            lines.append(f"| {layout} | {s['resumes']} | {pct(s['projects']['f1'])} | "
                         f"{pct(s['skills']['f1'])} | {pct(s['experience']['f1'])} |")
    return "\n".join(lines) + "\n"


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--delay", type=float, default=4.0, help="seconds between API calls (rate limits)")
    ap.add_argument("--parse-only", action="store_true")
    args = ap.parse_args()

    # Load .env before importing app code: app.core.llm builds the Gemini
    # client at import time and reads GEMINI_API_KEY then.
    from dotenv import load_dotenv
    load_dotenv()
    if args.parse_only and not os.getenv("GEMINI_API_KEY"):
        # The client refuses to build without a key; parse-only never calls it.
        os.environ["GEMINI_API_KEY"] = "unused-in-parse-only"
    from app.services.resume_service import ResumeValidationError, extract_text_from_pdf

    extract = None
    model = "parse-only"
    if not args.parse_only:
        from app.services.resume_service import extract_structured_resume as extract
        model = "gemini-2.5-flash"

    RESULTS.mkdir(exist_ok=True)
    scores, by_layout, latencies, coverages, rows = [], {}, [], [], []
    failures = 0
    for i, (meta, pdf, truth) in enumerate(load_set(args.limit)):
        text = extract_text_from_pdf(pdf)
        cov = text_coverage(text, truth)
        coverages.append(cov)
        row = {"id": meta["id"], "layout": meta["layout"], "cases": meta["cases"], "text_coverage": cov}

        if extract is not None:
            if i:
                await asyncio.sleep(args.delay)
            t0 = time.perf_counter()
            try:
                pred = (await extract(text)).model_dump()
            except ResumeValidationError as e:
                failures += 1
                row["error"] = str(e)[:300]
                print(f"{meta['id']}: FAILED ({row['error'][:80]})")
                rows.append(row)
                continue
            dt = time.perf_counter() - t0
            latencies.append(dt)
            s = score_resume(pred, truth)
            scores.append(s)
            by_layout.setdefault(meta["layout"], []).append(s)
            row.update(latency_s=round(dt, 2), projects_f1=round(s.projects.f1, 3),
                       skills_f1=round(s.skills.f1, 3), misfiled=s.misfiled, prediction=pred)
            print(f"{meta['id']} [{meta['layout']}]: {dt:.1f}s  projects F1 {s.projects.f1:.2f}  "
                  f"skills F1 {s.skills.f1:.2f}  misfiled {s.misfiled}")
        rows.append(row)

    summary = aggregate(scores)
    summary["resumes"] = len(rows)
    per_layout = {k: aggregate(v) for k, v in sorted(by_layout.items())}
    coverage = statistics.mean(coverages)
    report = {"model": model, "summary": summary, "per_layout": per_layout, "failures": failures,
              "text_coverage_mean": coverage, "latencies_s": latencies, "per_resume": rows}

    stem = "parse_only" if args.parse_only else "latest"
    (RESULTS / f"{stem}.json").write_text(json.dumps(report, indent=2) + "\n")
    md = to_markdown(summary, per_layout, latencies, failures, coverage, model)
    (RESULTS / f"{stem}.md").write_text(md)
    print("\n" + md)


if __name__ == "__main__":
    asyncio.run(main())
