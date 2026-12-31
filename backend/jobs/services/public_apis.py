"""Collect real India-focused job listings from free, no-key public job APIs."""
import html
import json
import re
from datetime import datetime, timezone as dt_timezone
from html.parser import HTMLParser
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.db import IntegrityError, transaction
from django.utils import timezone

from jobs.management.commands.import_jobs import COLUMNS, Command as CsvImporter
from jobs.models import CollectionRun, Company, Dataset, Job

USER_AGENT = "JobPulse/1.0 (+https://github.com/jobpulse)"

INDIAN_CITIES = {
    "bengaluru": ("Bengaluru", "Karnataka"),
    "bangalore": ("Bengaluru", "Karnataka"),
    "mumbai": ("Mumbai", "Maharashtra"),
    "navi mumbai": ("Navi Mumbai", "Maharashtra"),
    "bombay": ("Mumbai", "Maharashtra"),
    "pune": ("Pune", "Maharashtra"),
    "poona": ("Pune", "Maharashtra"),
    "hyderabad": ("Hyderabad", "Telangana"),
    "noida": ("Noida", "Uttar Pradesh"),
    "gurugram": ("Gurugram", "Haryana"),
    "gurgaon": ("Gurugram", "Haryana"),
    "new delhi": ("New Delhi", "Delhi"),
    "delhi": ("Delhi", "Delhi"),
    "chennai": ("Chennai", "Tamil Nadu"),
    "madras": ("Chennai", "Tamil Nadu"),
    "kolkata": ("Kolkata", "West Bengal"),
    "calcutta": ("Kolkata", "West Bengal"),
    "ahmedabad": ("Ahmedabad", "Gujarat"),
    "jaipur": ("Jaipur", "Rajasthan"),
    "kochi": ("Kochi", "Kerala"),
    "indore": ("Indore", "Madhya Pradesh"),
    "chandigarh": ("Chandigarh", "Chandigarh"),
    "coimbatore": ("Coimbatore", "Tamil Nadu"),
    "thiruvananthapuram": ("Thiruvananthapuram", "Kerala"),
    "trivandrum": ("Thiruvananthapuram", "Kerala"),
    "surat": ("Surat", "Gujarat"),
    "nagpur": ("Nagpur", "Maharashtra"),
    "vadodara": ("Vadodara", "Gujarat"),
    "bhubaneswar": ("Bhubaneswar", "Odisha"),
    "mysuru": ("Mysuru", "Karnataka"),
    "mysore": ("Mysuru", "Karnataka"),
    "visakhapatnam": ("Visakhapatnam", "Andhra Pradesh"),
    "lucknow": ("Lucknow", "Uttar Pradesh"),
    "bhopal": ("Bhopal", "Madhya Pradesh"),
    "madurai": ("Madurai", "Tamil Nadu"),
    "ludhiana": ("Ludhiana", "Punjab"),
    "mohali": ("Mohali", "Punjab"),
    "thane": ("Thane", "Maharashtra"),
    "ghaziabad": ("Ghaziabad", "Uttar Pradesh"),
    "faridabad": ("Faridabad", "Haryana"),
}

# Longer names first so "navi mumbai" matches before "mumbai", "new delhi" before "delhi".
SORTED_CITY_KEYS = sorted(INDIAN_CITIES.keys(), key=len, reverse=True)

INDIA_ELIGIBLE_WORDS = ("india", "apac", "worldwide", "anywhere", "asia", "global")

TECH_PATTERNS = [
    ("Python", r"\bpython\b"),
    ("Java", r"\bjava\b(?!script)"),
    ("JavaScript", r"\bjavascript\b|\bjs\b"),
    ("TypeScript", r"\btypescript\b"),
    ("React", r"\breact(?:\.js|js)?\b"),
    ("Next.js", r"\bnext\.?js\b"),
    ("Angular", r"\bangular\b"),
    ("Vue.js", r"\bvue(?:\.js|js)?\b"),
    ("Node.js", r"\bnode(?:\.js|js)?\b"),
    ("Django", r"\bdjango\b"),
    ("Flask", r"\bflask\b"),
    ("FastAPI", r"\bfastapi\b"),
    ("Spring Boot", r"\bspring\s*boot\b"),
    ("SQL", r"\bsql\b"),
    ("PostgreSQL", r"\bpostgres(?:ql)?\b"),
    ("MySQL", r"\bmysql\b"),
    ("MongoDB", r"\bmongodb\b"),
    ("Redis", r"\bredis\b"),
    ("AWS", r"\baws\b|amazon web services"),
    ("Azure", r"\bazure\b"),
    ("GCP", r"\bgcp\b|google cloud"),
    ("Docker", r"\bdocker\b"),
    ("Kubernetes", r"\bkubernetes\b|\bk8s\b"),
    ("Terraform", r"\bterraform\b"),
    ("CI/CD", r"\bci/cd\b"),
    ("Git", r"\bgit\b(?!hub)"),
    ("REST APIs", r"\brest(?:ful)?\s*apis?\b"),
    ("GraphQL", r"\bgraphql\b"),
    ("Go", r"\bgolang\b"),
    ("C++", r"\bc\+\+(?!\w)"),
    ("C#", r"\bc#(?!\w)|\.net\b"),
    ("Machine Learning", r"\bmachine\s+learning\b"),
    ("AI/ML", r"\bllm\b|\bgenerative\s+ai\b|\bdeep\s+learning\b"),
    ("Data Analysis", r"\bdata\s+analys(?:t|is|tics)\b"),
    ("Power BI", r"\bpower\s*bi\b"),
    ("Tableau", r"\btableau\b"),
    ("Excel", r"\bexcel\b"),
    ("HTML", r"\bhtml5?\b"),
    ("CSS", r"\bcss3?\b"),
    ("Linux", r"\blinux\b"),
    ("DevOps", r"\bdevops\b"),
    ("Kafka", r"\bkafka\b"),
    ("Spark", r"\bpyspark\b|\bapache\s+spark\b"),
    ("Airflow", r"\bairflow\b"),
    ("Snowflake", r"\bsnowflake\b"),
    ("Pandas", r"\bpandas\b"),
    ("PHP", r"\bphp\b"),
    ("Ruby", r"\bruby(?:\s+on\s+rails)?\b"),
    ("Kotlin", r"\bkotlin\b"),
    ("Swift", r"\bswift\b"),
    ("Flutter", r"\bflutter\b"),
    ("Salesforce", r"\bsalesforce\b"),
    ("SAP", r"\bsap\b"),
]
COMPILED_TECH = [(name, re.compile(pat, re.I)) for name, pat in TECH_PATTERNS]

CURRENCY_SYMBOLS = {"USD": "$", "EUR": "€", "GBP": "£", "INR": "₹", "CAD": "CA$", "AUD": "A$"}


class _TextExtractor(HTMLParser):
    BLOCK_TAGS = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "tr", "ul", "ol"}

    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag == "li":
            self.parts.append("\n• ")
        elif tag in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        self.parts.append(data)


def clean_html(value):
    raw = html.unescape(str(value or ""))
    if "<" not in raw and ">" not in raw:
        return "\n".join(line.strip() for line in raw.splitlines()).strip()
    parser = _TextExtractor()
    parser.feed(raw)
    text = html.unescape("".join(parser.parts))
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    lines = [line.strip() for line in text.splitlines()]
    return "\n".join(lines).strip()


def extract_skills(title, description, extra_tags=()):
    haystack = f"{title} {description[:6000]} {' '.join(str(t) for t in (extra_tags or []))}"
    return [name for name, pat in COMPILED_TECH if pat.search(haystack)][:12]


def find_indian_city(text):
    low = str(text or "").lower()
    for alias in SORTED_CITY_KEYS:
        if re.search(rf"\b{re.escape(alias)}\b", low):
            return INDIAN_CITIES[alias]
    return None


def is_india_eligible(geo_text):
    low = str(geo_text or "").lower()
    if find_indian_city(low):
        return True
    return any(re.search(rf"\b{w}\b", low) for w in INDIA_ELIGIBLE_WORDS)


def parse_india_location(geo_text, title="", description="", force_remote=False):
    """Map an India/India-eligible job to an Indian city (or Remote, India)."""
    hit = find_indian_city(geo_text) or find_indian_city(title) or find_indian_city(description[:500])
    if hit:
        canon, state = hit
        mode = "Remote" if (force_remote or "remote" in str(geo_text).lower()) else "Unknown"
        return canon, state, "India", mode
    return "Remote", "", "India", "Remote"


def parse_location(raw_loc, force_remote=False):
    """General helper kept for backwards compatibility and unit tests."""
    hit = find_indian_city(raw_loc)
    low = str(raw_loc or "").lower()
    if hit:
        canon, state = hit
        mode = "Remote" if force_remote or "remote" in low else "Unknown"
        return canon, state, "India", mode
    if "india" in low:
        return ("Remote" if (force_remote or "remote" in low) else "India"), "", "India", (
            "Remote" if (force_remote or "remote" in low) else "Unknown"
        )
    if force_remote or any(w in low for w in ("remote", "anywhere", "worldwide", "global")):
        return "Remote", "", "Global", "Remote"
    text = str(raw_loc or "").strip()
    if not text:
        return "", "", "Global", "Unknown"
    short = text.split(",")[0].strip()[:80]
    country = text.split(",")[-1].strip()[:80] if "," in text else short
    return short, "", country, "Unknown"


def format_salary(low, high, currency, period="annual"):
    if not (low or high):
        return ""
    sym = CURRENCY_SYMBOLS.get(str(currency or "").upper(), "")
    code = str(currency or "").upper()
    suffix = "/yr" if period == "annual" else "/mo" if period == "monthly" else ""

    def fmt(val):
        num = float(val)
        return f"{sym}{num:,.0f}" if sym else f"{num:,.0f}"

    if low and high:
        return f"{fmt(low)} – {fmt(high)} {code}{suffix}".strip()
    return f"{fmt(low or high)} {code}{suffix}".strip()


def fetch_json(url, timeout=25):
    req = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urlopen(req, timeout=timeout) as resp:
        return json.load(resp)


def fetch_date(value):
    if value is None or value == "":
        return ""
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, tz=dt_timezone.utc).date().isoformat()
    match = re.match(r"(\d{4}-\d{2}-\d{2})", str(value).strip())
    return match.group(1) if match else ""


def map_job_type(value):
    text = " ".join(value).lower() if isinstance(value, list) else str(value or "").lower()
    if "intern" in text:
        return "Internship"
    if "contract" in text or "freelance" in text:
        return "Contract"
    if "full" in text:
        return "Full-time"
    return "Other" if text.strip() else ""


def _base_row(**kwargs):
    row = dict.fromkeys(COLUMNS, "")
    row.update(kwargs)
    return row


def fetch_himalayas(pages=15):
    """Fetch India-eligible jobs from Himalayas' country=India search endpoint."""
    seen = {}
    for page in range(1, pages + 1):
        url = f"https://himalayas.app/jobs/api/search?{urlencode({'country': 'India', 'page': page})}"
        try:
            data = fetch_json(url)
        except (URLError, ValueError, OSError):
            break
        items = data.get("jobs") or []
        if not items:
            break
        for item in items:
            guid = str(item.get("guid") or item.get("applicationLink") or "")
            if not guid or guid in seen:
                continue
            locs = item.get("locationRestrictions") or []
            loc_str = ", ".join(str(x) for x in locs) if isinstance(locs, list) else str(locs)
            # Empty restrictions on Himalayas means worldwide remote (open to India).
            if loc_str and not is_india_eligible(loc_str):
                continue
            title = html.unescape(str(item.get("title") or "")).strip()
            desc = clean_html(item.get("description") or item.get("excerpt"))
            city, state, country, mode = parse_india_location(loc_str, title=title, description=desc, force_remote=True)
            low, high = item.get("minSalary"), item.get("maxSalary")
            cur = str(item.get("currency") or "").upper()
            period_raw = str(item.get("salaryPeriod") or "annual").lower()
            period = "monthly" if "month" in period_raw else "annual"
            display_sal = format_salary(low, high, cur, period) if (low or high) and cur else ""
            raw_cats = item.get("categories") or []
            skills = extract_skills(title, desc, [str(c).replace("-", " ") for c in raw_cats])
            company_slug = str(item.get("companySlug") or "").strip()
            row = _base_row(
                source_id=guid[-100:],
                title=title[:200],
                description=desc,
                company=html.unescape(str(item.get("companyName") or "")).strip()[:200],
                industry=(str(raw_cats[0]).replace("-", " ").title() if raw_cats else "")[:100],
                city=city,
                state=state,
                salary_min=str(low) if (cur == "INR" and low) else "",
                salary_max=str(high) if (cur == "INR" and high) else "",
                salary_period=period if (cur == "INR" and (low or high)) else "",
                currency="INR" if (cur == "INR" and (low or high)) else "",
                job_type=map_job_type(item.get("employmentType")),
                work_mode=mode,
                posted_date=fetch_date(item.get("pubDate")),
                source_url=str(item.get("applicationLink") or guid).strip(),
                skills=";".join(skills),
            )
            row["country"] = country
            seen[guid] = (row, {
                "companyLogo": str(item.get("companyLogo") or ""),
                "companyUrl": f"https://himalayas.app/companies/{company_slug}" if company_slug else "",
                "display_salary": display_sal,
                "geo": loc_str or "India / Worldwide",
            })
    return list(seen.values())


def fetch_jobicy():
    """Fetch India-eligible jobs from Jobicy."""
    queries = [
        {"count": 50, "geo": "india"},
        {"count": 50, "geo": "anywhere"},
        {"count": 50, "geo": "apac"},
    ]
    seen = {}
    for params in queries:
        try:
            data = fetch_json(f"https://jobicy.com/api/v2/remote-jobs?{urlencode(params)}")
        except (URLError, ValueError, OSError):
            continue
        for item in data.get("jobs") or []:
            jid = str(item.get("id") or "")
            if not jid or jid in seen:
                continue
            geo = str(item.get("jobGeo") or "")
            if not is_india_eligible(geo):
                continue
            title = html.unescape(str(item.get("jobTitle") or "")).strip()
            desc = clean_html(item.get("jobDescription") or item.get("jobExcerpt"))
            city, state, country, mode = parse_india_location(geo, title=title, description=desc, force_remote=True)
            low, high = item.get("annualSalaryMin"), item.get("annualSalaryMax")
            cur = str(item.get("salaryCurrency") or "").upper()
            display_sal = format_salary(low, high, cur, "annual") if (low or high) and cur else ""
            skills = extract_skills(title, desc, item.get("jobIndustry") or [])
            row = _base_row(
                source_id=jid,
                title=title[:200],
                description=desc,
                company=html.unescape(str(item.get("companyName") or "")).strip()[:200],
                industry="; ".join(str(x) for x in (item.get("jobIndustry") or []))[:100],
                city=city,
                state=state,
                salary_min=str(low) if (cur == "INR" and low) else "",
                salary_max=str(high) if (cur == "INR" and high) else "",
                salary_period="annual" if (cur == "INR" and (low or high)) else "",
                currency="INR" if (cur == "INR" and (low or high)) else "",
                job_type=map_job_type(item.get("jobType")),
                work_mode=mode,
                posted_date=fetch_date(item.get("pubDate")),
                source_url=str(item.get("url") or "").strip(),
                skills=";".join(skills),
            )
            row["country"] = country
            seen[jid] = (row, {
                "companyLogo": str(item.get("companyLogo") or ""),
                "display_salary": display_sal,
                "geo": geo,
            })
    return list(seen.values())


def fetch_remotive():
    """Fetch only India-eligible remote jobs from Remotive."""
    seen = {}
    for cat in ("software-dev", "data", "devops", "qa", "product", "design"):
        try:
            data = fetch_json(f"https://remotive.com/api/remote-jobs?{urlencode({'category': cat})}")
        except (URLError, ValueError, OSError):
            continue
        for item in data.get("jobs") or []:
            jid = str(item.get("id") or "")
            if not jid or jid in seen:
                continue
            geo = str(item.get("candidate_required_location") or "")
            if not is_india_eligible(geo):
                continue
            title = html.unescape(str(item.get("title") or "")).strip()
            desc = clean_html(item.get("description"))
            city, state, country, mode = parse_india_location(geo, title=title, description=desc, force_remote=True)
            skills = extract_skills(title, desc, item.get("tags") or [])
            row = _base_row(
                source_id=jid,
                title=title[:200],
                description=desc,
                company=html.unescape(str(item.get("company_name") or "")).strip()[:200],
                industry=str(item.get("category") or "")[:100],
                city=city,
                state=state,
                job_type=map_job_type(item.get("job_type")),
                work_mode=mode,
                posted_date=fetch_date(item.get("publication_date")),
                source_url=str(item.get("url") or "").strip(),
                skills=";".join(skills),
            )
            row["country"] = country
            seen[jid] = (row, {
                "companyLogo": str(item.get("company_logo") or ""),
                "display_salary": str(item.get("salary") or "").strip(),
                "geo": geo,
            })
    return list(seen.values())


def fetch_arbeitnow(pages=2):
    """Fetch only India-based listings from Arbeitnow."""
    seen = {}
    for page in range(1, pages + 1):
        try:
            data = fetch_json(f"https://www.arbeitnow.com/api/job-board-api?{urlencode({'page': page})}")
        except (URLError, ValueError, OSError):
            break
        items = data.get("data") or []
        if not items:
            break
        for item in items:
            slug = str(item.get("slug") or "")
            if not slug or slug in seen:
                continue
            loc = str(item.get("location") or "")
            if not (find_indian_city(loc) or "india" in loc.lower()):
                continue
            title = html.unescape(str(item.get("title") or "")).strip()
            desc = clean_html(item.get("description"))
            city, state, country, mode = parse_india_location(loc, title=title, description=desc, force_remote=bool(item.get("remote")))
            skills = extract_skills(title, desc, item.get("tags") or [])
            row = _base_row(
                source_id=slug[-100:],
                title=title[:200],
                description=desc,
                company=html.unescape(str(item.get("company_name") or "")).strip()[:200],
                industry="; ".join(str(t) for t in (item.get("tags") or [])[:2])[:100],
                city=city,
                state=state,
                job_type=map_job_type(item.get("job_types")),
                work_mode=mode,
                posted_date=fetch_date(item.get("created_at")),
                source_url=str(item.get("url") or "").strip(),
                skills=";".join(skills),
            )
            row["country"] = country
            seen[slug] = (row, {"display_salary": "", "geo": loc})
    return list(seen.values())


PROVIDERS = {
    "himalayas": {
        "source_name": "Himalayas",
        "source_reference": "https://himalayas.app/jobs/api/search?country=India",
        "coverage": "India & India-eligible remote roles",
        "period": "Listings live when collected",
        "licence": "Himalayas Public API (credit + direct link to original URL)",
        "fetcher": fetch_himalayas,
    },
    "jobicy": {
        "source_name": "Jobicy",
        "source_reference": "https://jobicy.com/api/v2/remote-jobs?geo=india",
        "coverage": "India-eligible remote roles",
        "period": "Listings live when collected",
        "licence": "Jobicy Public API (credit + direct link to original URL)",
        "fetcher": fetch_jobicy,
    },
    "remotive": {
        "source_name": "Remotive",
        "source_reference": "https://remotive.com/api/remote-jobs",
        "coverage": "India-eligible remote tech roles",
        "period": "Listings live when collected",
        "licence": "Remotive Public API (credit + direct link to original URL)",
        "fetcher": fetch_remotive,
    },
    "arbeitnow": {
        "source_name": "Arbeitnow",
        "source_reference": "https://www.arbeitnow.com/api/job-board-api",
        "coverage": "India listings from company ATS boards",
        "period": "Listings live when collected",
        "licence": "Arbeitnow Public Job Board API (credit + direct link)",
        "fetcher": fetch_arbeitnow,
    },
}


def collect_provider(key):
    cfg = PROVIDERS[key]
    source = cfg["source_name"]
    try:
        with transaction.atomic():
            run = CollectionRun.objects.create(source_name=source, queries=[[key, "India"]])
    except IntegrityError:
        raise RuntimeError("A collection is already running")
    errors = []
    try:
        items = cfg["fetcher"]()
        run.received_count = len(items)
        today = timezone.localdate()
        dataset, _ = Dataset.objects.update_or_create(
            source_name=source,
            defaults=dict(
                source_reference=cfg["source_reference"],
                collection_date=today,
                data_type="recent",
                coverage=cfg["coverage"],
                period=cfg["period"],
                licence=cfg["licence"],
            ),
        )
        importer = CsvImporter()
        for number, (row, extra) in enumerate(items, 1):
            try:
                with transaction.atomic():
                    result = importer.save_row(row, number, dataset)
                    if result != "skipped" and row["source_id"]:
                        Job.objects.filter(dataset=dataset, source_id=row["source_id"]).update(
                            original={**row, **extra}
                        )
                    if extra.get("companyUrl") and row["company"]:
                        Company.objects.filter(name__iexact=row["company"], website_url="").update(
                            website_url=extra["companyUrl"]
                        )
                setattr(run, f"{result}_count", getattr(run, f"{result}_count") + 1)
            except Exception as error:
                run.rejected_count += 1
                errors.append(f"Record {number}: {error}")
        run.status = "success" if not errors else "partial"
        if items and run.rejected_count == len(items):
            run.status = "failed"
    except Exception as error:
        run.status = "failed"
        errors.append(str(error))
    run.error_summary = "\n".join(errors[:20])[:2000]
    run.finished_at = timezone.now()
    run.save()
    return run
