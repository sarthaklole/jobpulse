from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from jobs.services.job_importer import collect as collect_youth4work
from jobs.services.public_apis import PROVIDERS, collect_provider


class Command(BaseCommand):
    help = "Collect live jobs from all configured public job sources (no API keys required)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--sources",
            default="himalayas,jobicy,remotive",
            help="Comma-separated sources: himalayas, jobicy, remotive, arbeitnow, youth4work",
        )

    def handle(self, *args, sources, **options):
        selected = [s.strip().lower() for s in sources.split(",") if s.strip()]
        valid = set(PROVIDERS) | {"youth4work"}
        unknown = [s for s in selected if s not in valid]
        if unknown:
            raise CommandError(f"Unknown sources: {', '.join(unknown)}. Valid: {', '.join(sorted(valid))}")
        failed = []
        for name in selected:
            if name == "youth4work":
                if not settings.JOB_PROVIDER_ENABLED:
                    self.stdout.write("youth4work: skipped (set JOB_PROVIDER_ENABLED=True to include)")
                    continue
                run = collect_youth4work()
            else:
                run = collect_provider(name)
            self.stdout.write(
                f"{name}: {run.status} — received {run.received_count}, created {run.created_count}, "
                f"updated {run.updated_count}, skipped {run.skipped_count}, rejected {run.rejected_count}"
            )
            if run.status == "failed":
                failed.append(f"{name}: {run.error_summary}")
        if failed:
            raise CommandError(" | ".join(failed))
