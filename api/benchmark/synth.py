# api/benchmark/synth.py
"""
Deterministic synthetic resumes with known ground truth.

Every person, school, company and contact detail here is invented. The data
covers the cases the extractor has to get right: different section headings,
resumes with no work experience, club roles that must not be counted as
experience, and long multi-page resumes.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

FIRST = ["Aarav", "Meera", "Kabir", "Ishita", "Rohan", "Tara", "Vikram", "Anaya",
         "Dev", "Niharika", "Arjun", "Sana", "Kiran", "Leela", "Omar", "Priya",
         "Rahul", "Zoya", "Neel", "Aditi"]
LAST = ["Varma", "Iyer", "Sethi", "Kulkarni", "Bhat", "Rao", "Menon", "Ghosh",
        "Pillai", "Desai", "Nair", "Chandra", "Joshi", "Reddy", "Kapoor", "Das"]

SCHOOLS = ["Northfield Institute of Technology", "Lakeview University",
           "Coastal Institute of Science", "Ridgeway College of Engineering",
           "Eastbrook Technical University", "Silverpine Institute of Technology"]
DEGREES = ["B.Tech in Computer Science", "B.Tech in Artificial Intelligence",
           "B.E. in Electronics and Communication", "B.Sc. in Mathematics and Computing",
           "M.Tech in Data Science"]
SCHOOL_BOARDS = ["Greenwood Senior Secondary School", "Hillcrest Public School",
                 "Riverside Academy"]

SKILL_POOL = ["Python", "C++", "Java", "SQL", "TypeScript", "JavaScript", "Go", "Rust",
              "PyTorch", "TensorFlow", "scikit-learn", "Pandas", "NumPy", "FastAPI",
              "Django", "Flask", "React", "Next.js", "Node.js", "PostgreSQL", "MongoDB",
              "Redis", "Docker", "Kubernetes", "AWS", "Git", "Linux", "OpenCV", "Spark"]

PROJECTS = [
    ("Smart Parking Detector", "Detects free parking spots from CCTV frames using a YOLO-based model and serves counts to a web dashboard.", ["Python", "PyTorch", "OpenCV", "FastAPI"]),
    ("Campus Lost and Found", "A web app where students post lost items and get matched with found reports by image similarity.", ["React", "Node.js", "MongoDB"]),
    ("Stock Sentiment Tracker", "Scrapes financial news, scores sentiment with a fine-tuned transformer and plots it against prices.", ["Python", "Hugging Face", "Pandas"]),
    ("Distributed Key-Value Store", "A Raft-replicated key-value store with leader election and log compaction.", ["Go", "gRPC"]),
    ("Handwritten Equation Solver", "Recognises handwritten math expressions and solves them step by step.", ["Python", "TensorFlow", "SymPy"]),
    ("Expense Splitter", "Mobile-friendly app that tracks shared expenses and minimises the number of settlements.", ["TypeScript", "Next.js", "PostgreSQL"]),
    ("Crop Disease Classifier", "Classifies leaf images into 12 disease classes and suggests treatments.", ["Python", "PyTorch", "Flask"]),
    ("Realtime Chat Server", "WebSocket chat server with rooms, presence and message history.", ["Node.js", "Redis", "Docker"]),
    ("Movie Recommender", "Hybrid recommender combining matrix factorisation with content features.", ["Python", "scikit-learn", "Spark"]),
    ("Compiler for Mini-C", "A compiler for a subset of C that emits x86-64 assembly, with register allocation.", ["C++", "LLVM"]),
    ("Traffic Signal Optimiser", "Reinforcement-learning agent that schedules signals in a SUMO traffic simulation.", ["Python", "PyTorch", "SUMO"]),
    ("Resume Keyword Matcher", "Ranks resumes against job descriptions using TF-IDF and embeddings.", ["Python", "FastAPI", "scikit-learn"]),
    ("Weather Station Dashboard", "Collects sensor data from an ESP32 station and shows live charts.", ["C", "JavaScript", "InfluxDB"]),
    ("Library Management System", "Desktop app for issuing, returning and reserving books with fine calculation.", ["Java", "MySQL"]),
    ("Fake News Detector", "Classifies news articles with a BiLSTM and explains predictions with attention maps.", ["Python", "TensorFlow"]),
    ("Portfolio Optimiser", "Mean-variance optimiser with transaction costs and a rolling backtest.", ["Python", "CVXPY", "NumPy"]),
    ("Drone Path Planner", "Plans collision-free paths for multiple drones using A* and velocity obstacles.", ["C++", "ROS"]),
    ("Code Snippet Search", "Semantic search over code snippets using sentence embeddings and a vector index.", ["Python", "FAISS", "FastAPI"]),
]

COMPANIES = [
    ("Brightwave Analytics", "Data Science Intern", "Built churn models and automated weekly reporting pipelines."),
    ("Orbital Systems", "Software Engineering Intern", "Implemented REST endpoints and cut p95 latency of the search service."),
    ("Nimbus Labs", "Machine Learning Intern", "Trained image classifiers and set up experiment tracking."),
    ("Department of Computer Science, Lakeview University", "Teaching Assistant", "Ran weekly labs for an introductory programming course."),
    ("Vision Lab, Northfield Institute of Technology", "Research Assistant", "Worked on self-supervised pretraining for medical images."),
    ("Kestrel Fintech", "Backend Intern", "Migrated payment reconciliation jobs to an event-driven pipeline."),
]

CLUBS = [
    ("Coding Club", "Coordinator"), ("Robotics Society", "Core Member"),
    ("Annual Tech Fest", "Events Head"), ("Entrepreneurship Cell", "Volunteer"),
    ("Music Club", "Secretary"), ("Debating Society", "Member"),
    ("Placement Cell", "Student Coordinator"),
]

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


@dataclass
class Person:
    """One synthetic resume. `truth()` returns the ExtractedResume-shaped dict."""
    rid: str
    layout: str
    name: str
    email: str
    phone: str
    education: list[dict]
    skills: list[str]
    projects: list[dict]
    experience: list[dict]
    positions: list[dict]
    headings: dict = field(default_factory=dict)
    notes: str = ""

    def truth(self) -> dict:
        return {
            "name": self.name,
            "email": self.email,
            "phone": self.phone,
            "education": self.education,
            "skills": self.skills,
            "projects": self.projects,
            "experience": self.experience,
            "positions_of_responsibility": self.positions,
        }


DEFAULT_HEADINGS = {
    "education": "Education", "skills": "Technical Skills", "projects": "Projects",
    "experience": "Experience", "positions": "Positions of Responsibility",
}
ALT_HEADINGS = [
    {"projects": "Personal Projects", "experience": "Work History", "positions": "Leadership"},
    {"projects": "Things I've Built", "positions": "Extracurricular Activities", "skills": "Skills"},
    {"projects": "Academic Projects", "experience": "Internships", "positions": "Clubs and Societies"},
]

LAYOUTS = ["classic", "two_column", "compact", "table"]


def _span(rng: random.Random, start_year: int) -> str:
    m = rng.randrange(0, 9)
    return f"{MONTHS[m]} {start_year} - {MONTHS[m + rng.randrange(1, 4)]} {start_year}"


def make_people(n: int = 20, seed: int = 2026) -> list[Person]:
    rng = random.Random(seed)
    people = []
    used_names = set()
    for i in range(n):
        while True:
            name = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
            if name not in used_names:
                used_names.add(name)
                break
        layout = LAYOUTS[i % len(LAYOUTS)]
        handle = name.lower().replace(" ", ".")
        email = f"{handle}@example.com"
        phone = f"+91 9{rng.randrange(10**8, 10**9)}"

        grad = rng.choice([2026, 2027, 2028])
        education = [{
            "institution": rng.choice(SCHOOLS),
            "degree": rng.choice(DEGREES),
            "year": f"{grad - 4} - {grad}",
            "cgpa": f"{rng.uniform(7.0, 9.8):.2f}",
        }]
        if rng.random() < 0.6:
            education.append({
                "institution": rng.choice(SCHOOL_BOARDS),
                "degree": "Class XII (CBSE)",
                "year": str(grad - 4),
                "cgpa": f"{rng.randrange(85, 99)}%",
            })

        skills = rng.sample(SKILL_POOL, rng.randrange(6, 12))

        # Case mix: index-driven so each tricky case appears regardless of seed.
        long_resume = i % 7 == 3
        n_proj = rng.randrange(5, 7) if long_resume else rng.randrange(2, 4)
        projects = [{"title": t, "description": d, "technologies": list(tech)}
                    for t, d, tech in rng.sample(PROJECTS, n_proj)]

        no_experience = i % 5 == 1
        experience = []
        if not no_experience:
            for company, role, desc in rng.sample(COMPANIES, rng.randrange(1, 3)):
                experience.append({"company": company, "role": role,
                                   "duration": _span(rng, grad - 1), "description": desc})

        por_heavy = i % 5 == 2
        positions = [{"organization": org, "role": role, "duration": f"{grad - 3} - {grad - 2}"}
                     for org, role in rng.sample(CLUBS, 4 if por_heavy else rng.randrange(0, 3))]

        headings = dict(DEFAULT_HEADINGS)
        if i % 3 == 2:
            headings.update(ALT_HEADINGS[(i // 3) % len(ALT_HEADINGS)])

        notes = []
        if long_resume:
            notes.append("long")
        if no_experience:
            notes.append("no-experience")
        if por_heavy:
            notes.append("club-heavy")
        if headings != DEFAULT_HEADINGS:
            notes.append("alt-headings")

        people.append(Person(
            rid=f"resume_{i + 1:02d}", layout=layout, name=name, email=email, phone=phone,
            education=education, skills=skills, projects=projects, experience=experience,
            positions=positions, headings=headings, notes=",".join(notes) or "standard",
        ))
    return people
