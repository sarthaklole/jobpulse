"""Download India listings from the Adzuna API into the CSV format import_jobs reads.
Needs ADZUNA_APP_ID and ADZUNA_APP_KEY environment variables."""
import csv, json, os, re, sys
from datetime import date
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import urlopen

ROLES = ["full stack developer", "data analyst", "java developer"]
PAGES = 4  # per role, up to 50 listings each; check the limits in your account
SKILLS = ["Python", "Java", "JavaScript", "React", "Node.js", "SQL", "Django", "Excel",
          "Power BI", "AWS", "Git", "HTML", "CSS", "Spring Boot", "REST APIs"]
COLUMNS = ("source_id title description company industry city state salary_min salary_max salary_period "
           "currency experience_min experience_max job_type work_mode posted_date source_url skills").split()

app_id, app_key = os.environ.get("ADZUNA_APP_ID"), os.environ.get("ADZUNA_APP_KEY")
if not (app_id and app_key):
    sys.exit("Set ADZUNA_APP_ID and ADZUNA_APP_KEY first.")

rows = {}
for role in ROLES:
    for page in range(1, PAGES + 1):
        query = urlencode(dict(app_id=app_id, app_key=app_key, what=role, results_per_page=50))
        try:
            with urlopen(f"https://api.adzuna.com/v1/api/jobs/in/search/{page}?{query}", timeout=30) as reply:
                results = json.load(reply)["results"]
        except (URLError, ValueError, KeyError) as error:
            sys.exit(f"Request failed for '{role}' page {page}: {error}")
        for job in results:
            area = job.get("location", {}).get("area", [])  # [country, state, district, ...]
            text = f"{job.get('title', '')} {job.get('description', '')}"
            # Adzuna's estimated salaries are not advertised salaries, so drop them.
            real = str(job.get("salary_is_predicted", "0")) == "0" and (job.get("salary_min") or job.get("salary_max"))
            kind = ("Contract" if job.get("contract_type") == "contract"
                    else "Full-time" if job.get("contract_time") == "full_time" else "")
            rows[job["id"]] = dict(
                source_id=job["id"], title=job.get("title", ""), description=job.get("description", ""),
                company=job.get("company", {}).get("display_name", ""),
                city=area[2] if len(area) > 2 else "", state=area[1] if len(area) > 1 else "",
                salary_min=job.get("salary_min", "") if real else "",
                salary_max=job.get("salary_max", "") if real else "",
                # Assumption: figures are yearly INR. Compare a few with the original ads.
                salary_period="annual" if real else "", currency="INR" if real else "",
                job_type=kind, posted_date=job.get("created", "")[:10], source_url=job.get("redirect_url", ""),
                skills=";".join(s for s in SKILLS if re.search(rf"(?<!\w){re.escape(s)}(?!\w)", text, re.I)))

if not rows:
    sys.exit("No listings returned; nothing written.")
here = Path(__file__).parent
with open(here / "adzuna_jobs.csv", "w", newline="", encoding="utf-8") as file:
    out = csv.DictWriter(file, COLUMNS, restval="")
    out.writeheader()
    out.writerows(rows.values())
today = date.today().isoformat()
meta = dict(source_name="Adzuna", source_reference="The Adzuna API, http://www.adzuna.co.uk/",
            collection_date=today, coverage="India: " + ", ".join(ROLES), period=f"Listings returned on {today}",
            licence="Adzuna API terms of service (personal and academic research)", data_type="recent")
(here / "adzuna_jobs.meta.json").write_text(json.dumps(meta, indent=2))
print(f"Saved {len(rows)} listings")
