"""Usage: python manage.py import_jobs ../data/sample_jobs.csv
Provenance is read from a matching .meta.json file next to the CSV.
Duplicate key: source_name + source_id, else title+company+city+posted_date+description."""
import hashlib
import json
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from jobs.models import Company, Dataset, Job, Location, Skill

COLUMNS = ["source_id", "title", "description", "company", "industry", "city", "state",
           "salary_min", "salary_max", "salary_period", "currency", "experience_min",
           "experience_max", "job_type", "work_mode", "posted_date", "source_url", "skills"]
SKILLS = {"js": "JavaScript", "javascript": "JavaScript", "reactjs": "React", "react.js": "React",
          "react": "React", "node": "Node.js", "nodejs": "Node.js", "node.js": "Node.js",
          "py": "Python", "python": "Python", "sql": "SQL", "mysql": "MySQL", "powerbi": "Power BI",
          "power bi": "Power BI", "html": "HTML", "css": "CSS", "aws": "AWS", "rest": "REST APIs",
          "rest api": "REST APIs", "rest apis": "REST APIs", "springboot": "Spring Boot"}
CITIES = {"bangalore": "Bengaluru", "bengaluru": "Bengaluru", "bombay": "Mumbai",
          "gurgaon": "Gurugram", "poona": "Pune", "madras": "Chennai"}
MODES = {"remote": "Remote", "wfh": "Remote", "hybrid": "Hybrid", "onsite": "Onsite",
         "on-site": "Onsite", "office": "Onsite"}
TYPES = {"full-time": "Full-time", "full time": "Full-time", "internship": "Internship",
         "intern": "Internship", "contract": "Contract"}


def number(text, name):
    if not text:
        return None
    try:
        value = Decimal(text.replace(",", ""))
    except InvalidOperation:
        raise ValueError(f"{name} is not a number: {text}")
    if not value.is_finite() or value < 0:
        raise ValueError(f"{name} must be zero or more")
    return value


def digest(*parts):
    return hashlib.sha256("|".join(parts).encode()).hexdigest()


class Command(BaseCommand):
    help = "Import job listings from a CSV file"

    def add_arguments(self, parser):
        parser.add_argument("csv_path")

    def handle(self, *args, csv_path, **options):
        try:
            frame = pd.read_csv(csv_path, dtype=str, keep_default_na=False)
            meta = json.loads(Path(csv_path).with_suffix(".meta.json").read_text())
            collected = date.fromisoformat(meta["collection_date"])
            source = meta["source_name"]
        except (OSError, ValueError, KeyError) as error:
            raise CommandError(f"Could not read input: {error!r}")
        missing = set(COLUMNS) - set(frame.columns)
        if missing:
            raise CommandError(f"Missing columns: {', '.join(sorted(missing))}")
        fields = ["source_reference", "coverage", "period", "licence", "data_type"]
        dataset, _ = Dataset.objects.update_or_create(
            source_name=source,
            defaults={"collection_date": collected, **{f: meta[f] for f in fields}})
        counts = dict(created=0, updated=0, skipped=0, rejected=0)
        for line, row in enumerate(frame.to_dict("records"), start=2):
            row = {key: " ".join(str(value).split()) for key, value in row.items()}
            try:
                with transaction.atomic():
                    counts[self.save_row(row, line, dataset)] += 1
            except Exception as error:  # one bad row must not stop the import
                counts["rejected"] += 1
                self.stderr.write(f"Line {line} rejected: {error}")
        self.stdout.write(", ".join(f"{k}: {v}" for k, v in counts.items()))

    def save_row(self, row, line, dataset):
        if not row["title"]:
            raise ValueError("title is required")
        city = CITIES.get(row["city"].lower(), row["city"].title())
        source = dataset.source_name
        if row["source_id"]:
            key = digest(source, row["source_id"])
        else:
            key = digest(source, *(row[f].lower() for f in ["title", "company", "posted_date", "description"]), city.lower())
        row_hash = digest(*(row[c] for c in COLUMNS), dataset.data_type)
        old = Job.objects.filter(fingerprint=key).first()
        if old and old.row_hash == row_hash:
            return "skipped"

        low, high = number(row["salary_min"], "salary_min"), number(row["salary_max"], "salary_max")
        # Only INR with a known period can be compared. Never guess.
        factor = {"annual": 1, "monthly": 12}.get(row["salary_period"].lower())
        if factor and row["currency"].upper() == "INR":
            low, high = (v * factor if v is not None else None for v in (low, high))
            period = "annual"
        else:
            low = high = None
            period = ""
        exp_low = number(row["experience_min"], "experience_min")
        exp_high = number(row["experience_max"], "experience_max")
        for a, b, name in [(low, high, "salary"), (exp_low, exp_high, "experience")]:
            if a is not None and b is not None and a > b:
                raise ValueError(f"{name} minimum is above maximum")
        try:
            posted = date.fromisoformat(row["posted_date"]) if row["posted_date"] else None
        except ValueError:
            posted = None
            self.stderr.write(f"Line {line}: bad date stored as unknown")
        url = row["source_url"] or None
        if url and (urlparse(url).scheme not in ("http", "https") or not urlparse(url).netloc or " " in url or len(url) > 500):
            url = None
            self.stderr.write(f"Line {line}: invalid URL removed")

        company = None
        if row["company"]:
            company = (Company.objects.filter(name__iexact=row["company"]).first()
                       or Company.objects.create(name=row["company"], industry=row["industry"]))
        country = (row.get("country") or "India").strip() or "India"
        location, _ = Location.objects.get_or_create(city=city, state=row["state"].title(), country=country)
        job, created = Job.objects.update_or_create(fingerprint=key, defaults=dict(
            row_hash=row_hash, source_id=row["source_id"], title=row["title"],
            description=row["description"], company=company, location=location,
            salary_min_inr=low, salary_max_inr=high, salary_period=period,
            experience_min_years=exp_low, experience_max_years=exp_high,
            job_type=TYPES.get(row["job_type"].lower(), "Other" if row["job_type"] else ""),
            work_mode=MODES.get(row["work_mode"].lower(), "Unknown"), posted_date=posted,
            source_name=source, source_url=url, original=row, dataset=dataset,
            collected_at=timezone.make_aware(datetime.combine(dataset.collection_date, time())),
            is_historical=dataset.data_type != "recent"))
        names = {s.strip() for s in row["skills"].split(";") if s.strip()}
        found = []
        for name in names:
            name = SKILLS.get(name.lower(), name.title())
            found.append(Skill.objects.get_or_create(name=name)[0])
        job.skills.set(set(found))
        return "created" if created else "updated"
