from datetime import date

import pytest
from django.contrib.auth.models import User
from rest_framework.test import APIClient

from .models import Application, Company, Job, StatusHistory
from .skills import find_skills, match_skills


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def user(db):
    return User.objects.create_user("alice", "a@example.com", "Pass12345")


@pytest.fixture
def other_user(db):
    return User.objects.create_user("bob", "b@example.com", "Pass12345")


@pytest.fixture
def auth_client(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.fixture
def job(user):
    company = Company.objects.create(name="Infosys")
    return Job.objects.create(
        user=user,
        company=company,
        title="Python Developer",
        required_skills=["python", "django", "sql"],
    )


# ---------- Authentication ----------

def test_register_hashes_password(api_client, db):
    res = api_client.post(
        "/api/auth/register/",
        {"username": "newuser", "email": "n@example.com", "password": "Pass12345"},
        format="json",
    )
    assert res.status_code == 201
    created = User.objects.get(username="newuser")
    assert created.password != "Pass12345"
    assert created.check_password("Pass12345")


def test_login_returns_tokens(api_client, user):
    res = api_client.post(
        "/api/auth/login/",
        {"username": "alice", "password": "Pass12345"},
        format="json",
    )
    assert res.status_code == 200
    assert "access" in res.data and "refresh" in res.data


def test_jobs_require_login(api_client, db):
    assert api_client.get("/api/jobs/").status_code == 401


# ---------- Permissions ----------

def test_user_sees_only_own_jobs(auth_client, other_user, job):
    Job.objects.create(user=other_user, company=job.company, title="Secret job")
    res = auth_client.get("/api/jobs/")
    assert res.status_code == 200
    assert res.data["count"] == 1


def test_cannot_apply_to_another_users_job(auth_client, other_user, job):
    other_job = Job.objects.create(user=other_user, company=job.company, title="Secret job")
    res = auth_client.post(
        "/api/applications/",
        {"job": other_job.id, "applied_date": "2026-12-03"},
        format="json",
    )
    assert res.status_code == 400


# ---------- Status history ----------

def test_status_change_is_logged(auth_client, job):
    app = Application.objects.create(job=job, applied_date=date(2026, 12, 3))
    res = auth_client.patch(
        f"/api/applications/{app.id}/", {"status": "interview"}, format="json"
    )
    assert res.status_code == 200
    history = StatusHistory.objects.get(application=app)
    assert history.old_status == "applied"
    assert history.new_status == "interview"


# ---------- Match score ----------

def test_match_score():
    result = match_skills(["python", "django"], ["Python", "Django", "SQL"])
    assert result["score"] == 67
    assert result["matched"] == ["python", "django"]
    assert result["missing"] == ["sql"]


def test_match_score_with_no_job_skills():
    assert match_skills(["python"], [])["score"] == 0


def test_find_skills_uses_whole_words():
    found = find_skills("I know JavaScript and Python")
    assert "javascript" in found
    assert "python" in found
    assert "java" not in found