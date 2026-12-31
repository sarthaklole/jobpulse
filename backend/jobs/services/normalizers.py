"""Turn a Youth4work job into the row format import_jobs already understands."""
import re

from jobs.management.commands.import_jobs import COLUMNS


def text(value):
    if isinstance(value, dict):
        value = value.get("name")
    return str(value or "").strip()


def number_range(value):
    """'0.6 to 1.75', '3 - 6' or {'min':..,'max':..} -> (low, high). Unclear -> (None, None)."""
    if isinstance(value, dict):
        value = f"{value.get('min', '')} - {value.get('max', '')}"
    found = re.findall(r"\d+(?:\.\d+)?", str(value or ""))
    return (float(found[0]), float(found[1])) if len(found) == 2 else (None, None)


def normalize(job):
    row = dict.fromkeys(COLUMNS, "")
    for column, key in [("source_id", "id"), ("title", "title"), ("description", "description"),
                        ("company", "company"), ("city", "city"), ("state", "state"),
                        ("job_type", "type"), ("source_url", "url")]:
        row[column] = text(job.get(key))
    row["description"] = row["description"] or text(job.get("summary"))
    row["posted_date"] = text(job.get("posted"))[:10]
    if row["city"].lower() == "work from home":
        row["city"], row["work_mode"] = "", "Remote"
    low, high = number_range(job.get("salaryLakhsPerYear") or job.get("salary"))
    if low is not None and 0 < low <= high < 1000:  # lakhs a year; anything else is unclear
        row.update(salary_min=str(round(low * 100000)), salary_max=str(round(high * 100000)),
                   salary_period="annual", currency="INR")
    low, high = number_range(job.get("experienceYears") or job.get("experience"))
    if low is not None and low <= high:
        row.update(experience_min=str(low), experience_max=str(high))
    raw_skills = job.get("skills") or []
    if isinstance(raw_skills, str):
        raw_skills = [s.strip() for s in raw_skills.split(",")]
    row["skills"] = ";".join(filter(None, map(text, raw_skills)))
    return row
