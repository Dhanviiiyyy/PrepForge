# api/benchmark/scoring.py
"""
Field-level scoring of an extracted resume against ground truth.

Pure Python (no app or LLM imports) so it can be unit-tested on its own.

Scalar fields (name, email, phone) score 1 if they match after normalisation.
List fields are scored as sets: each predicted item is matched to at most one
true item, and precision / recall / F1 are computed from the matches.
Unmatched predictions are false positives, which is how invented
(hallucinated) entries show up.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher

TITLE_MATCH = 0.80      # fuzzy threshold for titles and organisation names


def norm(s: str | None) -> str:
    s = (s or "").lower()
    s = re.sub(r"[^a-z0-9+#.]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def digits(s: str | None) -> str:
    d = re.sub(r"\D", "", s or "")
    return d[-10:]                          # ignore country code differences


def similar(a: str | None, b: str | None) -> float:
    a, b = norm(a), norm(b)
    if not a or not b:
        return 0.0
    if a in b or b in a:
        return 1.0
    return SequenceMatcher(None, a, b).ratio()


@dataclass
class PRF:
    tp: int = 0
    fp: int = 0
    fn: int = 0

    def __iadd__(self, other: "PRF") -> "PRF":
        self.tp += other.tp
        self.fp += other.fp
        self.fn += other.fn
        return self

    @property
    def precision(self) -> float:
        return self.tp / (self.tp + self.fp) if self.tp + self.fp else 1.0

    @property
    def recall(self) -> float:
        return self.tp / (self.tp + self.fn) if self.tp + self.fn else 1.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if p + r else 0.0


def match_items(pred: list, true: list, key, threshold: float = TITLE_MATCH):
    """Greedy one-to-one matching by best similarity on `key`.
    Returns (PRF, list of (pred_item, true_item) pairs)."""
    candidates = sorted(
        ((similar(key(p), key(t)), i, j) for i, p in enumerate(pred) for j, t in enumerate(true)),
        reverse=True,
    )
    used_p, used_t, pairs = set(), set(), []
    for score, i, j in candidates:
        if score < threshold:
            break
        if i in used_p or j in used_t:
            continue
        used_p.add(i)
        used_t.add(j)
        pairs.append((pred[i], true[j]))
    prf = PRF(tp=len(pairs), fp=len(pred) - len(pairs), fn=len(true) - len(pairs))
    return prf, pairs


def set_prf(pred: list[str], true: list[str]) -> PRF:
    p, t = {norm(x) for x in pred if norm(x)}, {norm(x) for x in true if norm(x)}
    tp = len(p & t)
    return PRF(tp=tp, fp=len(p) - tp, fn=len(t) - tp)


@dataclass
class ResumeScore:
    name: bool
    email: bool
    phone: bool
    skills: PRF
    education: PRF
    projects: PRF
    project_tech: PRF
    experience: PRF
    positions: PRF
    misfiled: int           # club roles filed as experience, or jobs filed as positions

    @property
    def perfect_projects(self) -> bool:
        return self.projects.fp == 0 and self.projects.fn == 0


def score_resume(pred: dict, true: dict) -> ResumeScore:
    proj, proj_pairs = match_items(pred.get("projects", []), true["projects"], lambda x: x.get("title"))
    tech = PRF()
    for p, t in proj_pairs:
        tech += set_prf(p.get("technologies", []), t.get("technologies", []))

    edu, _ = match_items(pred.get("education", []), true["education"], lambda x: x.get("institution"))
    exp, _ = match_items(pred.get("experience", []), true["experience"], lambda x: x.get("company"))
    por, _ = match_items(pred.get("positions_of_responsibility", []),
                         true["positions_of_responsibility"], lambda x: x.get("organization"))

    # Items put in the wrong bucket (the prompt's experience-vs-club distinction).
    club_as_job, _ = match_items(pred.get("experience", []), true["positions_of_responsibility"],
                                 lambda x: x.get("company") or x.get("organization"))
    job_as_club, _ = match_items(pred.get("positions_of_responsibility", []), true["experience"],
                                 lambda x: x.get("organization") or x.get("company"))

    return ResumeScore(
        name=norm(pred.get("name")) == norm(true["name"]),
        email=norm(pred.get("email")) == norm(true["email"]),
        phone=digits(pred.get("phone")) == digits(true["phone"]),
        skills=set_prf(pred.get("skills", []), true["skills"]),
        education=edu,
        projects=proj,
        project_tech=tech,
        experience=exp,
        positions=por,
        misfiled=club_as_job.tp + job_as_club.tp,
    )


LIST_FIELDS = ["skills", "education", "projects", "project_tech", "experience", "positions"]


def aggregate(scores: list[ResumeScore]) -> dict:
    """Micro-averaged precision / recall / F1 per list field, plus scalar accuracy."""
    n = len(scores)
    out: dict = {"resumes": n}
    if not n:
        return out
    for f in ("name", "email", "phone"):
        out[f"{f}_accuracy"] = sum(getattr(s, f) for s in scores) / n
    for f in LIST_FIELDS:
        tot = PRF()
        for s in scores:
            tot += getattr(s, f)
        out[f] = {"precision": tot.precision, "recall": tot.recall, "f1": tot.f1,
                  "tp": tot.tp, "fp": tot.fp, "fn": tot.fn}
    out["misfiled_items"] = sum(s.misfiled for s in scores)
    out["all_projects_exact"] = sum(s.perfect_projects for s in scores) / n
    return out


def text_coverage(text: str, truth: dict) -> float:
    """Share of ground-truth strings that appear in the parsed PDF text.
    Measures the PDF-parsing stage separately from the LLM stage."""
    hay = norm(text)
    needles = [truth["name"], truth["email"], *truth["skills"]]
    needles += [p["title"] for p in truth["projects"]]
    needles += [e["company"] for e in truth["experience"]]
    needles += [x["organization"] for x in truth["positions_of_responsibility"]]
    needles += [e["institution"] for e in truth["education"]]
    needles = [norm(n) for n in needles if norm(n)]
    return sum(n in hay for n in needles) / len(needles) if needles else 1.0
