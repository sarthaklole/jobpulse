from unittest.mock import patch

from django.conf import settings
from django.core.management import call_command
from django.test import TestCase

from jobs.models import Job
from jobs.services.job_importer import collect
from jobs.services.normalizers import normalize
from jobs.services.youth4work_client import ProviderError

FAKE = {"id": "1", "title": "Python Developer", "company": "Test Co", "city": "Pune",
        "salaryLakhsPerYear": "3 - 5", "experienceYears": "0 - 1", "skills": ["Python"],
        "url": "https://www.youth4work.com/job/1", "posted": "2026-12-01"}
FETCH = "jobs.services.job_importer.fetch_jobs"


class CollectorTests(TestCase):
    def test_normalise_handles_missing_values(self):
        self.assertEqual(normalize(FAKE)["salary_min"], "300000")
        self.assertEqual(normalize({"title": "X"})["salary_min"], "")

    def test_repeat_does_not_duplicate_and_change_updates(self):
        with patch(FETCH, return_value=[FAKE]):
            self.assertEqual(collect().created_count, 1)
            self.assertEqual(collect().skipped_count, 1)
        with patch(FETCH, return_value=[{**FAKE, "title": "Senior Python Developer"}]):
            self.assertEqual(collect().updated_count, 1)
        self.assertEqual(Job.objects.count(), 1)
        self.assertEqual(self.client.get("/api/jobs/").json()["count"], 1)

    def test_outage_keeps_jobs(self):
        with patch(FETCH, return_value=[FAKE]):
            collect()
        with patch(FETCH, side_effect=ProviderError("down")):
            self.assertEqual(collect().status, "failed")
        self.assertEqual(Job.objects.count(), 1)

    def test_csv_import_still_works(self):
        call_command("import_jobs", str(settings.BASE_DIR.parent / "data" / "sample_jobs.csv"), verbosity=0)
        self.assertEqual(Job.objects.count(), 120)

    def test_skill_and_company_filters_and_company_website(self):
        with patch(FETCH, return_value=[
            {**FAKE, "id": "10", "companyWebsite": "https://testco.in", "skills": ["Python", "SQL"]},
            {**FAKE, "id": "11", "title": "Java Developer", "company": "Other Co", "skills": ["Java"]},
            {**FAKE, "id": "12", "title": "Probe Role QA Engineer", "companyWebsite": "https://example.com"},
        ]):
            run = collect()
            self.assertEqual(run.created_count, 2)
        py = self.client.get("/api/jobs/?skill=Python").json()
        self.assertEqual(py["count"], 1)
        self.assertEqual(py["results"][0]["company_website"], "https://testco.in")
        co = self.client.get("/api/jobs/?company=Other%20Co").json()
        self.assertEqual(co["count"], 1)
        self.assertEqual(co["results"][0]["title"], "Java Developer")

    def test_city_alias_and_partial_filtering(self):
        with patch(FETCH, return_value=[
            {**FAKE, "id": "20", "city": "Bengaluru", "skills": ["Python"]},
            {**FAKE, "id": "21", "city": "Pune", "skills": ["Java"]},
            {**FAKE, "id": "22", "city": "Work from home", "skills": ["React"]},
        ]):
            collect()
        self.assertEqual(self.client.get("/api/jobs/?city=Bangalore").json()["count"], 1)
        self.assertEqual(self.client.get("/api/jobs/?city=bengaluru").json()["count"], 1)
        self.assertEqual(self.client.get("/api/jobs/?city=Pun").json()["count"], 1)
        self.assertEqual(self.client.get("/api/jobs/?city=Remote").json()["count"], 1)
        self.assertEqual(self.client.get("/api/jobs/?source=Youth4work").json()["count"], 3)

    def test_public_api_helpers(self):
        from jobs.services.public_apis import clean_html, extract_skills, parse_location
        self.assertEqual(clean_html("<p>Hello <b>world</b></p><ul><li>One</li></ul>"), "Hello world\n\n• One")
        self.assertIn("Java", extract_skills("Java Engineer", "Built REST APIs with SQL"))
        self.assertNotIn("Java", extract_skills("JavaScript Engineer", "React and TypeScript"))
        self.assertEqual(parse_location("Bangalore, India"), ("Bengaluru", "Karnataka", "India", "Unknown"))
        self.assertEqual(parse_location("Worldwide", force_remote=True), ("Remote", "", "Global", "Remote"))
