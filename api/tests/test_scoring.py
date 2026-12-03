import copy

import pytest

from benchmark.scoring import PRF, aggregate, digits, match_items, score_resume, set_prf, text_coverage


def test_perfect_prediction_scores_one(sample_truth):
    s = score_resume(copy.deepcopy(sample_truth), sample_truth)
    assert s.name and s.email and s.phone
    for f in (s.skills, s.education, s.projects, s.project_tech, s.experience, s.positions):
        assert f.f1 == 1.0
    assert s.misfiled == 0 and s.perfect_projects


def test_missing_and_invented_projects(sample_truth):
    pred = copy.deepcopy(sample_truth)
    pred["projects"] = pred["projects"][1:] + [
        {"title": "Quantum Toaster", "description": "made up", "technologies": []}]
    s = score_resume(pred, sample_truth)
    n = len(sample_truth["projects"])
    assert (s.projects.tp, s.projects.fp, s.projects.fn) == (n - 1, 1, 1)
    assert not s.perfect_projects


def test_titles_match_despite_small_differences():
    prf, pairs = match_items([{"title": "smart parking detector."}],
                             [{"title": "Smart Parking Detector"}], lambda x: x["title"])
    assert prf.tp == 1 and len(pairs) == 1


def test_matching_is_one_to_one():
    prf, _ = match_items([{"t": "Chat Server"}, {"t": "Chat Server"}], [{"t": "Chat Server"}],
                         lambda x: x["t"])
    assert (prf.tp, prf.fp, prf.fn) == (1, 1, 0)


def test_club_role_filed_as_experience_is_counted(sample_truth):
    truth = copy.deepcopy(sample_truth)
    truth["positions_of_responsibility"] = [{"organization": "Coding Club", "role": "Coordinator",
                                             "duration": "2024 - 2025"}]
    pred = copy.deepcopy(truth)
    pred["positions_of_responsibility"] = []
    pred["experience"] = truth["experience"] + [
        {"company": "Coding Club", "role": "Coordinator", "duration": None, "description": "club"}]
    s = score_resume(pred, truth)
    assert s.misfiled == 1
    assert s.experience.fp == 1 and s.positions.fn == 1


def test_skills_are_case_and_punctuation_insensitive():
    prf = set_prf(["pytorch", "C++", "next.js "], ["PyTorch", "C++", "Next.js", "Go"])
    assert (prf.tp, prf.fp, prf.fn) == (3, 0, 1)


def test_phone_ignores_formatting_and_country_code():
    assert digits("+91 98765 43210") == digits("9876543210")


def test_empty_lists_count_as_perfect():
    assert PRF().f1 == 1.0


def test_aggregate_is_micro_averaged(sample_truth):
    good = score_resume(copy.deepcopy(sample_truth), sample_truth)
    empty = copy.deepcopy(sample_truth)
    empty["skills"] = []
    bad = score_resume(empty, sample_truth)
    agg = aggregate([good, bad])
    n = len(sample_truth["skills"])
    assert agg["skills"]["recall"] == pytest.approx(n / (2 * n))
    assert agg["resumes"] == 2


def test_text_coverage(sample_truth):
    assert text_coverage("nothing useful here", sample_truth) < 0.1
