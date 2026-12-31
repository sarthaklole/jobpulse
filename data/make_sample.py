"""Creates FICTIONAL sample listings for development. Not real vacancies."""
import csv, json, random
from pathlib import Path

random.seed(7)
here = Path(__file__).parent
roles = {"Full Stack Developer": ["React", "nodejs", "JavaScript", "SQL", "REST APIs"],
         "Data Analyst": ["SQL", "Python", "Excel", "powerbi", "Statistics"],
         "Java Developer": ["Java", "springboot", "SQL", "REST", "Git"]}
cities = [("Pune", "Maharashtra"), ("Bangalore", "Karnataka"), ("Hyderabad", "Telangana"), ("Mumbai", "Maharashtra")]
columns = ("source_id title description company industry city state salary_min salary_max salary_period "
           "currency experience_min experience_max job_type work_mode posted_date source_url skills").split()
with open(here / "sample_jobs.csv", "w", newline="") as file:
    out = csv.DictWriter(file, columns)
    out.writeheader()
    for i in range(1, 121):
        title = random.choice(list(roles))
        city, state = random.choice(cities)
        exp = random.randint(0, 5)
        low = (3 + exp) * 100000 + random.randrange(0, 200000, 25000)
        paid = random.random() < 0.7
        picks = random.sample(roles[title], random.randint(3, 5))
        out.writerow(dict(zip(columns, [f"S{i:03}", title, f"Sample listing for a {title}.",
            f"Sample Company {random.choice('ABCDEFGH')}", "Software", city, state,
            low if paid else "", low + 300000 if paid else "", "annual" if paid else "", "INR" if paid else "",
            exp, exp + 2, random.choice(["Full-time"] * 4 + ["Internship", "Contract"]),
            random.choice(["Remote", "Hybrid", "Onsite", ""]), f"2026-{random.randint(10, 11)}-{random.randint(1, 28):02}",
            "", ";".join(picks)])))
meta = dict(source_name="JobPulse synthetic sample", source_reference="data/make_sample.py",
            collection_date="2026-12-28", coverage="4 Indian cities, 3 roles (fictional)",
            period="Oct-Nov 2026 (fictional)", licence="Generated for this project", data_type="sample")
(here / "sample_jobs.meta.json").write_text(json.dumps(meta, indent=2))
