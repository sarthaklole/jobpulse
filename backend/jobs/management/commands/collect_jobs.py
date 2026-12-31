import json

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from jobs.services.job_importer import collect
from jobs.services.youth4work_client import ProviderError, fetch_jobs


class Command(BaseCommand):
    help = "Collect listings from Youth4work"

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="print raw records, save nothing")
        parser.add_argument("--max-pages", type=int, default=None, help="override JOB_MAX_PAGES")
        parser.add_argument("--all-live", action="store_true", help="browse all live listings across all companies")
        parser.add_argument("--refresh", action="store_true", help="re-fetch details for already-stored jobs")

    def handle(self, *args, dry_run=False, max_pages=None, all_live=False, refresh=False, **options):
        if dry_run:
            try:
                jobs = fetch_jobs(settings.JOB_QUERIES[:1], 1)
            except ProviderError as error:
                raise CommandError(str(error))
            self.stdout.write(json.dumps(jobs[:3], indent=2))
            return
        if not settings.JOB_PROVIDER_ENABLED:
            raise CommandError("Disabled. Check the provider's terms, then set JOB_PROVIDER_ENABLED=True")
        try:
            queries = [["", ""]] if all_live else None
            run = collect(queries=queries, max_pages=max_pages, refresh=refresh)
        except RuntimeError as error:
            raise CommandError(str(error))
        self.stdout.write(f"{run.status}: received {run.received_count}, created {run.created_count}, "
                          f"updated {run.updated_count}, skipped {run.skipped_count}, rejected {run.rejected_count}")
        if run.status == "failed":
            raise CommandError(run.error_summary)
