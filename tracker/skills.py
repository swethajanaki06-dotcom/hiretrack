import re

import pdfplumber

SKILLS = [
    "python", "django", "flask", "fastapi", "sql", "postgresql", "mysql",
    "mongodb", "javascript", "react", "html", "css", "git", "github",
    "docker", "aws", "rest api", "redis", "celery", "linux", "pandas",
    "numpy", "machine learning", "java", "c++", "typescript", "node.js",
    "pytest", "jwt", "api", "oop", "data structures",
]


def extract_text(file_path):
    text = ""
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            text += (page.extract_text() or "") + "\n"
    return text


def find_skills(text):
    text = text.lower()
    found = []
    for skill in SKILLS:
        # whole-word match so "java" does not match "javascript"
        pattern = r"(?<![a-z0-9])" + re.escape(skill) + r"(?![a-z0-9])"
        if re.search(pattern, text):
            found.append(skill)
    return found


def match_skills(resume_skills, job_skills):
    resume_set = {s.lower().strip() for s in resume_skills}

    job_list = []
    for s in job_skills:
        s = s.lower().strip()
        if s and s not in job_list:
            job_list.append(s)

    matched = [s for s in job_list if s in resume_set]
    missing = [s for s in job_list if s not in resume_set]
    score = round(len(matched) / len(job_list) * 100) if job_list else 0

    return {"score": score, "matched": matched, "missing": missing}