from datetime import timedelta
from urllib.parse import urlparse

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from jobs.management.commands.import_jobs import Command as CsvImporter
from jobs.models import CollectionRun, Company, Dataset, Job

from .normalizers import normalize
from .youth4work_client import URL, fetch_jobs

SOURCE = "Youth4work"


def valid_company_site(value):
    text = str(value or "").strip()
    parsed = urlparse(text)
    if parsed.scheme in ("http", "https") and parsed.netloc and "example.com" not in parsed.netloc.lower() and len(text) <= 200:
        return text
    return ""


def collect(queries=None, max_pages=None, refresh=False):
    queries = queries or settings.JOB_QUERIES
    CollectionRun.objects.filter(status="running", started_at__lt=timezone.now() - timedelta(hours=2)).update(
        status="failed", error_summary="abandoned")
    try:
        with transaction.atomic():  # the database allows only one "running" row
            run = CollectionRun.objects.create(source_name=SOURCE, queries=queries)
    except IntegrityError:
        raise RuntimeError("A collection is already running")
    errors = []
    try:
        existing = set()
        if not refresh:
            existing = set(Job.objects.filter(source_name=SOURCE).exclude(source_id="").values_list("source_id", flat=True))
        try:
            raw_jobs = fetch_jobs(queries, max_pages or settings.JOB_MAX_PAGES, skip_ids=existing)
        except TypeError:
            # Backward compatibility for tests/mocks expecting (queries, max_pages).
            raw_jobs = fetch_jobs(queries, max_pages or settings.JOB_MAX_PAGES)
        # Drop Youth4work's own staging/probe test listing if returned by the live feed.
        jobs = [j for j in raw_jobs if not (
            "probe role" in str(j.get("title", "")).lower()
            and "example.com" in str(j.get("companyWebsite", "")).lower()
        )]
        run.received_count = len(jobs)
        today = timezone.localdate()
        dataset, _ = Dataset.objects.get_or_create(source_name=SOURCE, defaults=dict(
            source_reference=URL, collection_date=today, data_type="recent",
            coverage="Live Youth4work listings", period="Listings live when collected",
            licence="Youth4work terms, https://www.youth4work.com/"))
        dataset.collection_date = today
        importer = CsvImporter()
        for number, raw in enumerate(jobs, 1):
            try:
                with transaction.atomic():
                    row = normalize(raw)
                    result = importer.save_row(row, number, dataset)
                    if result != "skipped" and row["source_id"]:
                        Job.objects.filter(dataset=dataset, source_id=row["source_id"]).update(original=raw)
                    site = valid_company_site(raw.get("companyWebsite"))
                    if site and row["company"]:
                        Company.objects.filter(name__iexact=row["company"], website_url="").update(website_url=site)
                setattr(run, f"{result}_count", getattr(run, f"{result}_count") + 1)
            except Exception as error:
                run.rejected_count += 1
                errors.append(f"Record {number}: {error}")
        run.status = "success" if not errors else "partial"
        if jobs and run.rejected_count == len(jobs):
            run.status = "failed"
        else:
            dataset.save()  # last successful update
    except Exception as error:
        run.status = "failed"
        errors.append(str(error))
    run.error_summary = "\n".join(errors[:20])[:2000]
    run.finished_at = timezone.now()
    run.save()
    return run
