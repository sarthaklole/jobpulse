"""JobPulse — Streamlit app for live Indian job discovery & market intelligence.

Deploy on Streamlit Community Cloud with Main file path: `streamlit_app.py`.
Local configuration is read from `.env` (via python-dotenv); on Streamlit Cloud,
add the same keys under App Settings -> Secrets.
"""
from __future__ import annotations

import asyncio
import html
import json
import os
import re
from collections import Counter
from datetime import datetime, timezone as dt_timezone
from html.parser import HTMLParser
from statistics import median
from urllib.error import URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

import pandas as pd
import plotly.express as px
import streamlit as st

try:
    from dotenv import load_dotenv

    load_dotenv(override=False)
except ImportError:
    pass


# ---------------------------------------------------------------------------
# Config helpers (reads Streamlit secrets first, then .env / OS environment)
# ---------------------------------------------------------------------------
def get_config(key: str, default: str = "") -> str:
    try:
        if key in st.secrets:
            return str(st.secrets[key])
    except Exception:
        pass
    return str(os.environ.get(key, default))


ENABLED_SOURCES = [
    s.strip().lower()
    for s in get_config("JOBPULSE_SOURCES", "himalayas,jobicy,remotive").split(",")
    if s.strip()
]
HIMALAYAS_PAGES = max(1, min(30, int(get_config("HIMALAYAS_PAGES", "12") or "12")))
CACHE_TTL = max(60, int(get_config("CACHE_TTL_SECONDS", "3600") or "3600"))
YOUTH4WORK_ENABLED = get_config("JOB_PROVIDER_ENABLED", "False").lower() in ("1", "true", "yes")
YOUTH4WORK_MAX_PAGES = max(1, min(10, int(get_config("JOB_MAX_PAGES", "2") or "2")))
YOUTH4WORK_QUERIES = [
    ((q.split("|") + [""])[:2] if q != "*" else ["", ""])
    for q in get_config("JOB_QUERIES", "python;java;full stack;data analyst;software engineer;react").split(";")
    if q.strip()
]

USER_AGENT = "JobPulse-Streamlit/1.0"
MIN_SAMPLE = 5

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
SORTED_CITY_KEYS = sorted(INDIAN_CITIES.keys(), key=len, reverse=True)
CITY_ALIASES = {
    "bangalore": ["bengaluru", "bangalore"],
    "bengaluru": ["bengaluru", "bangalore"],
    "bombay": ["mumbai", "bombay"],
    "mumbai": ["mumbai", "bombay"],
    "gurgaon": ["gurugram", "gurgaon"],
    "gurugram": ["gurugram", "gurgaon"],
    "poona": ["pune", "poona"],
    "pune": ["pune", "poona"],
    "madras": ["chennai", "madras"],
    "chennai": ["chennai", "madras"],
    "delhi": ["delhi", "new delhi", "ncr"],
    "new delhi": ["new delhi", "delhi"],
    "calcutta": ["kolkata", "calcutta"],
    "kolkata": ["kolkata", "calcutta"],
}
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


# ---------------------------------------------------------------------------
# Text & parsing utilities
# ---------------------------------------------------------------------------
class _TextExtractor(HTMLParser):
    BLOCK_TAGS = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "tr", "ul", "ol"}

    def __init__(self):
        super().__init__()
        self.parts: list[str] = []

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


def clean_html(value: str | None) -> str:
    raw = html.unescape(str(value or ""))
    if "<" not in raw and ">" not in raw:
        return "\n".join(line.strip() for line in raw.splitlines()).strip()
    parser = _TextExtractor()
    parser.feed(raw)
    text = html.unescape("".join(parser.parts))
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return "\n".join(line.strip() for line in text.splitlines()).strip()


def safe_url(value: str | None) -> str:
    text = str(value or "").strip()
    parsed = urlparse(text)
    if parsed.scheme in ("http", "https") and parsed.netloc and "example.com" not in parsed.netloc.lower():
        return text
    return ""


def extract_skills(title: str, description: str, extra_tags=()) -> list[str]:
    haystack = f"{title} {description[:6000]} {' '.join(str(t) for t in (extra_tags or []))}"
    return [name for name, pat in COMPILED_TECH if pat.search(haystack)][:12]


def find_indian_city(text: str | None):
    low = str(text or "").lower()
    for alias in SORTED_CITY_KEYS:
        if re.search(rf"\b{re.escape(alias)}\b", low):
            return INDIAN_CITIES[alias]
    return None


def is_india_eligible(geo_text: str | None) -> bool:
    low = str(geo_text or "").lower()
    if find_indian_city(low):
        return True
    return any(re.search(rf"\b{w}\b", low) for w in INDIA_ELIGIBLE_WORDS)


def parse_india_location(geo_text: str, title: str = "", description: str = "", force_remote: bool = False):
    hit = find_indian_city(geo_text) or find_indian_city(title) or find_indian_city(description[:500])
    if hit:
        canon, state = hit
        mode = "Remote" if (force_remote or "remote" in str(geo_text).lower()) else "Onsite/Hybrid"
        return canon, state, mode
    return "Remote", "", "Remote"


def parse_date(value) -> str:
    if value is None or value == "":
        return ""
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, tz=dt_timezone.utc).date().isoformat()
    match = re.match(r"(\d{4}-\d{2}-\d{2})", str(value).strip())
    return match.group(1) if match else ""


def map_job_type(value) -> str:
    text = " ".join(value).lower() if isinstance(value, list) else str(value or "").lower()
    if "intern" in text:
        return "Internship"
    if "contract" in text or "freelance" in text:
        return "Contract"
    if "full" in text:
        return "Full-time"
    return "Other" if text.strip() else "Not listed"


def format_salary(low, high, currency: str, period: str = "annual") -> str:
    if not (low or high):
        return ""
    cur = str(currency or "").upper()
    sym = CURRENCY_SYMBOLS.get(cur, "")
    suffix = "/yr" if period == "annual" else "/mo" if period == "monthly" else ""

    def fmt(val):
        num = float(val)
        return f"{sym}{num:,.0f}" if sym else f"{num:,.0f}"

    if low and high:
        return f"{fmt(low)} – {fmt(high)} {cur}{suffix}".strip()
    return f"{fmt(low or high)} {cur}{suffix}".strip()


def format_inr_lakhs(val: float | None) -> str:
    if val is None:
        return "—"
    lakhs = float(val) / 100000
    return f"₹{lakhs:.1f} L" if lakhs >= 10 else f"₹{lakhs:.2f} L"


def fetch_json(url: str, timeout: int = 25) -> dict:
    req = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urlopen(req, timeout=timeout) as resp:
        return json.load(resp)


# ---------------------------------------------------------------------------
# Live India-only collectors (zero API keys required)
# ---------------------------------------------------------------------------
def fetch_himalayas(pages: int = 12) -> list[dict]:
    jobs: list[dict] = []
    seen: set[str] = set()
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
            if loc_str and not is_india_eligible(loc_str):
                continue
            seen.add(guid)
            title = html.unescape(str(item.get("title") or "")).strip()
            desc = clean_html(item.get("description") or item.get("excerpt"))
            city, state, mode = parse_india_location(loc_str, title=title, description=desc, force_remote=True)
            low, high = item.get("minSalary"), item.get("maxSalary")
            cur = str(item.get("currency") or "").upper()
            period = "monthly" if "month" in str(item.get("salaryPeriod") or "").lower() else "annual"
            inr_mid = None
            if cur == "INR" and low and high:
                factor = 12 if period == "monthly" else 1
                inr_mid = ((float(low) + float(high)) / 2) * factor
            raw_cats = item.get("categories") or []
            slug = str(item.get("companySlug") or "").strip()
            jobs.append(
                {
                    "id": f"him-{guid[-48:]}",
                    "title": title,
                    "company": html.unescape(str(item.get("companyName") or "Unknown")).strip(),
                    "company_url": f"https://himalayas.app/companies/{slug}" if slug else "",
                    "city": city,
                    "state": state,
                    "work_mode": mode,
                    "job_type": map_job_type(item.get("employmentType")),
                    "posted_date": parse_date(item.get("pubDate")),
                    "salary_display": format_salary(low, high, cur, period) if (low or high) and cur else "",
                    "salary_inr_mid": inr_mid,
                    "skills": extract_skills(title, desc, [str(c).replace("-", " ") for c in raw_cats]),
                    "description": desc,
                    "source": "Himalayas",
                    "source_url": safe_url(item.get("applicationLink") or guid),
                }
            )
    return jobs


def fetch_jobicy() -> list[dict]:
    jobs: list[dict] = []
    seen: set[str] = set()
    for params in ({"count": 50, "geo": "india"}, {"count": 50, "geo": "anywhere"}, {"count": 50, "geo": "apac"}):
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
            seen.add(jid)
            title = html.unescape(str(item.get("jobTitle") or "")).strip()
            desc = clean_html(item.get("jobDescription") or item.get("jobExcerpt"))
            city, state, mode = parse_india_location(geo, title=title, description=desc, force_remote=True)
            low, high = item.get("annualSalaryMin"), item.get("annualSalaryMax")
            cur = str(item.get("salaryCurrency") or "").upper()
            inr_mid = (float(low) + float(high)) / 2 if (cur == "INR" and low and high) else None
            jobs.append(
                {
                    "id": f"job-{jid}",
                    "title": title,
                    "company": html.unescape(str(item.get("companyName") or "Unknown")).strip(),
                    "company_url": "",
                    "city": city,
                    "state": state,
                    "work_mode": mode,
                    "job_type": map_job_type(item.get("jobType")),
                    "posted_date": parse_date(item.get("pubDate")),
                    "salary_display": format_salary(low, high, cur, "annual") if (low or high) and cur else "",
                    "salary_inr_mid": inr_mid,
                    "skills": extract_skills(title, desc, item.get("jobIndustry") or []),
                    "description": desc,
                    "source": "Jobicy",
                    "source_url": safe_url(item.get("url")),
                }
            )
    return jobs


def fetch_remotive() -> list[dict]:
    jobs: list[dict] = []
    seen: set[str] = set()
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
            seen.add(jid)
            title = html.unescape(str(item.get("title") or "")).strip()
            desc = clean_html(item.get("description"))
            city, state, mode = parse_india_location(geo, title=title, description=desc, force_remote=True)
            jobs.append(
                {
                    "id": f"rem-{jid}",
                    "title": title,
                    "company": html.unescape(str(item.get("company_name") or "Unknown")).strip(),
                    "company_url": "",
                    "city": city,
                    "state": state,
                    "work_mode": mode,
                    "job_type": map_job_type(item.get("job_type")),
                    "posted_date": parse_date(item.get("publication_date")),
                    "salary_display": str(item.get("salary") or "").strip(),
                    "salary_inr_mid": None,
                    "skills": extract_skills(title, desc, item.get("tags") or []),
                    "description": desc,
                    "source": "Remotive",
                    "source_url": safe_url(item.get("url")),
                }
            )
    return jobs


def fetch_youth4work() -> tuple[list[dict], str | None]:
    """Optional Youth4work MCP collector (only runs when JOB_PROVIDER_ENABLED=True)."""
    if not YOUTH4WORK_ENABLED:
        return [], "Youth4work disabled (set JOB_PROVIDER_ENABLED=True in .env / Secrets to enable)."
    try:
        from mcp import ClientSession
        from mcp.client.streamable_http import streamablehttp_client
    except ImportError:
        return [], "Install `mcp>=1.9,<2` to enable Youth4work MCP."

    async def _run():
        out: dict[str, dict] = {}
        async with streamablehttp_client("https://mcp.youth4work.com/public/mcp", timeout=30) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()

                async def call(name, args):
                    await asyncio.sleep(1.05)
                    res = await asyncio.wait_for(session.call_tool(name, args), 30)
                    if res.isError:
                        return {}
                    return res.structuredContent or json.loads(res.content[0].text)

                for query, city in YOUTH4WORK_QUERIES:
                    for page in range(1, YOUTH4WORK_MAX_PAGES + 1):
                        args = {"page": page}
                        if query:
                            args["query"] = query
                        if city:
                            args["city"] = city
                        data = await call("search_jobs", args)
                        items = data.get("results") or data.get("jobs") or []
                        if not items:
                            break
                        for item in items:
                            key = str(item.get("id") or "")
                            if not key or key in out:
                                continue
                            detail = await call("get_job", {"job_id": int(key)})
                            merged = {**item, **(detail.get("job", detail) if isinstance(detail, dict) else {})}
                            title = str(merged.get("title") or "").strip()
                            site = str(merged.get("companyWebsite") or "").lower()
                            if "probe role" in title.lower() and "example.com" in site:
                                continue
                            raw_city = str(merged.get("city") or "").strip()
                            hit = find_indian_city(raw_city)
                            if raw_city.lower() == "work from home":
                                canon_city, state, mode = "Remote", "", "Remote"
                            elif hit:
                                canon_city, state = hit
                                mode = "Unknown"
                            else:
                                canon_city = raw_city.title() or "Unknown"
                                state = str(merged.get("state") or "").title()
                                mode = "Unknown"
                            sal_raw = str(merged.get("salaryLakhsPerYear") or "").strip()
                            nums = re.findall(r"\d+(?:\.\d+)?", sal_raw)
                            inr_mid = None
                            sal_disp = ""
                            if len(nums) == 2 and 0 < float(nums[0]) <= float(nums[1]) < 1000:
                                lo, hi = float(nums[0]) * 100000, float(nums[1]) * 100000
                                inr_mid = (lo + hi) / 2
                                sal_disp = f"{format_inr_lakhs(lo)} – {format_inr_lakhs(hi)} / yr"
                            raw_skills = merged.get("skills") or []
                            if isinstance(raw_skills, str):
                                raw_skills = [s.strip() for s in raw_skills.split(",") if s.strip()]
                            skills = [str(s).strip() for s in raw_skills if str(s).strip()]
                            desc = clean_html(merged.get("description") or merged.get("summary"))
                            out[key] = {
                                "id": f"y4w-{key}",
                                "title": title,
                                "company": str(merged.get("company") or "Unknown").strip(),
                                "company_url": safe_url(merged.get("companyWebsite") or merged.get("companyUrl")),
                                "city": canon_city,
                                "state": state,
                                "work_mode": mode,
                                "job_type": map_job_type(merged.get("type")),
                                "posted_date": parse_date(merged.get("posted")),
                                "salary_display": sal_disp,
                                "salary_inr_mid": inr_mid,
                                "skills": skills or extract_skills(title, desc),
                                "description": desc,
                                "source": "Youth4work",
                                "source_url": safe_url(merged.get("url")),
                            }
                        if not data.get("hasMore"):
                            break
        return list(out.values())

    try:
        return asyncio.run(_run()), None
    except Exception as exc:
        return [], f"Youth4work fetch skipped: {exc}"


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def load_live_jobs(sources_key: tuple[str, ...]) -> tuple[list[dict], list[str], str]:
    all_jobs: list[dict] = []
    warnings: list[str] = []
    seen_sigs: set[tuple[str, str, str]] = set()

    for src in sources_key:
        fetched: list[dict] = []
        if src == "himalayas":
            fetched = fetch_himalayas(pages=HIMALAYAS_PAGES)
        elif src == "jobicy":
            fetched = fetch_jobicy()
        elif src == "remotive":
            fetched = fetch_remotive()
        elif src == "youth4work":
            fetched, warn = fetch_youth4work()
            if warn:
                warnings.append(warn)
        for job in fetched:
            sig = (job["title"].lower(), job["company"].lower(), job["city"].lower())
            if sig in seen_sigs:
                continue
            seen_sigs.add(sig)
            all_jobs.append(job)

    all_jobs.sort(key=lambda j: j.get("posted_date") or "", reverse=True)
    updated_at = datetime.now().strftime("%d %b %Y, %I:%M %p")
    return all_jobs, warnings, updated_at


# ---------------------------------------------------------------------------
# Filtering helpers
# ---------------------------------------------------------------------------
def city_matches(job: dict, query: str) -> bool:
    q = query.strip().lower()
    if not q:
        return True
    if q == "remote":
        return job["city"].lower() == "remote" or job["work_mode"].lower() == "remote"
    terms = CITY_ALIASES.get(q, [q])
    job_city = job["city"].lower()
    return any(term in job_city for term in terms)


def filter_jobs(
    jobs: list[dict],
    search: str = "",
    city: str = "",
    skill: str = "",
    source: str = "All",
    work_mode: str = "All",
    job_type: str = "All",
    sort_by: str = "Newest first",
) -> list[dict]:
    out = jobs
    if source and source != "All":
        out = [j for j in out if j["source"] == source]
    if work_mode and work_mode != "All":
        out = [j for j in out if j["work_mode"] == work_mode]
    if job_type and job_type != "All":
        out = [j for j in out if j["job_type"] == job_type]
    if city.strip():
        out = [j for j in out if city_matches(j, city)]
    if skill.strip():
        sk = skill.strip().lower()
        out = [j for j in out if any(s.lower() == sk for s in j["skills"])]
    if search.strip():
        q = search.strip().lower()
        out = [
            j
            for j in out
            if q in j["title"].lower()
            or q in j["company"].lower()
            or q in j["description"].lower()
            or any(q in s.lower() for s in j["skills"])
        ]
    if sort_by == "Company A–Z":
        out = sorted(out, key=lambda j: j["company"].lower())
    elif sort_by == "Highest INR salary":
        out = sorted(out, key=lambda j: (j["salary_inr_mid"] is not None, j["salary_inr_mid"] or 0), reverse=True)
    else:
        out = sorted(out, key=lambda j: j.get("posted_date") or "", reverse=True)
    return out


# ---------------------------------------------------------------------------
# UI styling & rendering
# ---------------------------------------------------------------------------
CUSTOM_CSS = """
<style>
  .jp-hero {
    background: linear-gradient(135deg, #0f766e 0%, #0d9488 55%, #14b8a6 100%);
    color: #ffffff;
    padding: 1.4rem 1.8rem;
    border-radius: 14px;
    margin-bottom: 1.2rem;
    box-shadow: 0 10px 24px -14px rgba(13, 148, 136, 0.55);
  }
  .jp-hero h1 { margin: 0; font-size: 1.85rem; font-weight: 800; letter-spacing: -0.025em; color: #fff; }
  .jp-hero p { margin: 0.35rem 0 0; font-size: 0.95rem; opacity: 0.93; color: #fff; }
  .jp-kpi {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-top: 3px solid #0d9488;
    border-radius: 12px;
    padding: 0.95rem 1.1rem;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
  }
  .jp-kpi-label { font-size: 0.72rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; color: #64748b; }
  .jp-kpi-value { font-size: 1.55rem; font-weight: 800; color: #0f172a; margin-top: 0.25rem; line-height: 1.15; }
  .jp-kpi-sub { font-size: 0.78rem; color: #64748b; margin-top: 0.2rem; }
  .jp-card {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
    padding: 1.1rem 1.25rem;
    margin-bottom: 0.5rem;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
  }
  .jp-card-head { display: flex; justify-content: space-between; gap: 1rem; align-items: flex-start; flex-wrap: wrap; }
  .jp-title { font-size: 1.08rem; font-weight: 700; color: #0f172a; margin: 0; }
  .jp-meta { font-size: 0.87rem; color: #475569; margin: 0.2rem 0 0.65rem; }
  .jp-badge {
    display: inline-block; padding: 0.18rem 0.6rem; border-radius: 999px;
    font-size: 0.72rem; font-weight: 700; background: #ccfbf1; color: #115e59;
    border: 1px solid #99f6e4;
  }
  .jp-pill {
    display: inline-block; padding: 0.16rem 0.55rem; margin: 0 0.35rem 0.3rem 0;
    border-radius: 6px; font-size: 0.77rem; background: #f8fafc;
    border: 1px solid #e2e8f0; color: #334155;
  }
  .jp-pill.salary { background: #ecfdf5; border-color: #a7f3d0; color: #065f46; font-weight: 600; }
  .jp-skill {
    display: inline-block; padding: 0.14rem 0.52rem; margin: 0 0.3rem 0.25rem 0;
    border-radius: 999px; font-size: 0.74rem; background: #f1f5f9;
    border: 1px solid #e2e8f0; color: #334155; font-weight: 500;
  }
  .jp-cta {
    display: inline-block; margin-top: 0.55rem; padding: 0.38rem 0.85rem;
    border-radius: 8px; background: #0d9488; color: #ffffff !important;
    font-size: 0.82rem; font-weight: 600; text-decoration: none !important;
  }
  .jp-cta:hover { background: #0f766e; }
  .jp-footer { font-size: 0.8rem; color: #64748b; border-top: 1px solid #e2e8f0; padding-top: 1rem; margin-top: 2rem; }
</style>
"""


def kpi_card(label: str, value: str, sub: str):
    st.markdown(
        f"""
        <div class="jp-kpi">
          <div class="jp-kpi-label">{html.escape(label)}</div>
          <div class="jp-kpi-value">{html.escape(value)}</div>
          <div class="jp-kpi-sub">{html.escape(sub)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_job_card(job: dict):
    title = html.escape(job["title"])
    company = html.escape(job["company"])
    city = html.escape(job["city"] + (f", {job['state']}" if job.get("state") else ""))
    source = html.escape(job["source"])
    pills = []
    if job.get("salary_display"):
        pills.append(f'<span class="jp-pill salary">{html.escape(job["salary_display"])}</span>')
    if job.get("work_mode") and job["work_mode"] != "Unknown":
        pills.append(f'<span class="jp-pill">{html.escape(job["work_mode"])}</span>')
    if job.get("job_type") and job["job_type"] != "Not listed":
        pills.append(f'<span class="jp-pill">{html.escape(job["job_type"])}</span>')
    if job.get("posted_date"):
        pills.append(f'<span class="jp-pill">Posted {html.escape(job["posted_date"])}</span>')
    skills_html = "".join(f'<span class="jp-skill">{html.escape(s)}</span>' for s in job["skills"][:10])
    comp_link = (
        f' · <a href="{html.escape(job["company_url"])}" target="_blank" rel="noopener noreferrer">Company</a>'
        if job.get("company_url")
        else ""
    )
    cta = (
        f'<a class="jp-cta" href="{html.escape(job["source_url"])}" target="_blank" rel="noopener noreferrer">Open original listing ↗</a>'
        if job.get("source_url")
        else ""
    )
    st.markdown(
        f"""
        <div class="jp-card">
          <div class="jp-card-head">
            <div>
              <div class="jp-title">{title}</div>
              <div class="jp-meta">{company} · {city}{comp_link}</div>
            </div>
            <span class="jp-badge">{source}</span>
          </div>
          <div>{''.join(pills)}</div>
          <div style="margin-top:0.35rem">{skills_html}</div>
          {cta}
        </div>
        """,
        unsafe_allow_html=True,
    )
    if job.get("description"):
        with st.expander("View job description"):
            st.write(job["description"][:3500] + ("…" if len(job["description"]) > 3500 else ""))


def main():
    st.set_page_config(
        page_title="JobPulse — India Job Discovery & Market Intelligence",
        page_icon="📈",
        layout="wide",
    )
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

    # Sidebar controls
    with st.sidebar:
        st.markdown("### JobPulse")
        st.caption("India-focused live job intelligence")
        if st.button("🔄 Refresh live data", width="stretch"):
            load_live_jobs.clear()
            st.rerun()
        st.divider()
        st.markdown("**Active sources**")
        for s in ENABLED_SOURCES:
            st.markdown(f"- `{s.title()}`")
        st.caption("Configure via `.env` locally or **App Settings → Secrets** on Streamlit Cloud.")

    with st.spinner("Fetching live India job listings…"):
        all_jobs, warnings, updated_at = load_live_jobs(tuple(ENABLED_SOURCES))

    st.markdown(
        f"""
        <div class="jp-hero">
          <h1>JobPulse India</h1>
          <p>Live job discovery &amp; market intelligence across Indian cities and India-eligible remote tech roles · {len(all_jobs):,} listings · Updated {html.escape(updated_at)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    for w in warnings:
        st.info(w)

    if not all_jobs:
        st.error("No live listings could be fetched right now. Check your internet connection or click Refresh in the sidebar.")
        return

    # Shared session state for clickable cross-tab city/skill selection
    st.session_state.setdefault("jp_city", "")
    st.session_state.setdefault("jp_skill", "")
    st.session_state.setdefault("jp_page", 1)

    def set_city(cname: str):
        st.session_state["jp_city"] = cname
        st.session_state["jp_skill"] = ""
        st.session_state["jp_page"] = 1

    def set_page(page_num: int):
        st.session_state["jp_page"] = page_num

    skill_counts = Counter(s for j in all_jobs for s in j["skills"])
    city_counts = Counter(j["city"] for j in all_jobs if j.get("city"))
    source_counts = Counter(j["source"] for j in all_jobs)
    company_counts = Counter(j["company"] for j in all_jobs if j.get("company"))
    inr_salaries = [j["salary_inr_mid"] for j in all_jobs if j["salary_inr_mid"] is not None]

    tab_dash, tab_jobs, tab_skills, tab_insights = st.tabs(
        ["📊 Dashboard", "🔎 Job Seeker", "🛠️ Skills", "💡 Market Insights"]
    )

    # ---- TAB 1: DASHBOARD ----
    with tab_dash:
        c1, c2, c3, c4, c5 = st.columns(5)
        with c1:
            kpi_card("Live Listings", f"{len(all_jobs):,}", f"Across {len(source_counts)} sources")
        with c2:
            kpi_card("Companies", f"{len(company_counts):,}", "Unique employers")
        with c3:
            remote_n = sum(1 for j in all_jobs if j["work_mode"] == "Remote")
            kpi_card("Remote Eligible", f"{remote_n:,}", f"{round(100 * remote_n / len(all_jobs))}% of total")
        with c4:
            kpi_card("Indian Cities", f"{len(city_counts):,}", "Mapped locations")
        with c5:
            top_sk = skill_counts.most_common(1)[0] if skill_counts else ("—", 0)
            kpi_card("Top Skill", top_sk[0], f"{top_sk[1]} listings ({round(100 * top_sk[1] / len(all_jobs), 1)}%)")

        st.write("")
        left, right = st.columns(2)
        with left:
            top_skills_df = pd.DataFrame(
                [{"Skill": k, "Listings": v, "Share (%)": round(100 * v / len(all_jobs), 1)} for k, v in skill_counts.most_common(12)]
            )
            if not top_skills_df.empty:
                fig_sk = px.bar(
                    top_skills_df.sort_values("Listings"),
                    x="Share (%)",
                    y="Skill",
                    orientation="h",
                    title="Most mentioned skills (% of listings)",
                    color_discrete_sequence=["#0d9488"],
                    hover_data=["Listings"],
                )
                fig_sk.update_layout(height=390, margin=dict(l=10, r=16, t=42, b=10), yaxis_title="")
                st.plotly_chart(fig_sk, width="stretch")
        with right:
            top_cities_df = pd.DataFrame(
                [{"City": k, "Listings": v} for k, v in city_counts.most_common(12)]
            )
            if not top_cities_df.empty:
                fig_ct = px.bar(
                    top_cities_df.sort_values("Listings"),
                    x="Listings",
                    y="City",
                    orientation="h",
                    title="Listings by Indian city / location",
                    color_discrete_sequence=["#0f766e"],
                )
                fig_ct.update_layout(height=390, margin=dict(l=10, r=16, t=42, b=10), yaxis_title="")
                st.plotly_chart(fig_ct, width="stretch")

        src_df = pd.DataFrame([{"Source": k, "Listings": v} for k, v in source_counts.most_common()])
        st.caption("Sources: " + " · ".join(f"**{r.Source}** ({r.Listings})" for r in src_df.itertuples()))

    # ---- TAB 2: JOB SEEKER ----
    with tab_jobs:
        f1, f2, f3, f4 = st.columns([2, 1.3, 1, 1])
        with f1:
            search = st.text_input("Search title, company, or keyword", placeholder="e.g. Python, Backend, Data Analyst…")
        with f2:
            city_input = st.text_input(
                "Search by city (India)",
                key="jp_city",
                placeholder="e.g. Bengaluru, Pune, Mumbai, Remote…",
            )
        with f3:
            source_sel = st.selectbox("Source", ["All"] + sorted(source_counts.keys()))
        with f4:
            sort_by = st.selectbox("Sort by", ["Newest first", "Company A–Z", "Highest INR salary"])

        # Quick city pills (clicking shows ALL roles in that city)
        st.caption("Quick-select Indian city (shows all roles):")
        city_items = city_counts.most_common(7)
        city_cols = st.columns(len(city_items) + 1)
        for i, (cname, ccount) in enumerate(city_items):
            with city_cols[i]:
                st.button(
                    f"{cname} ({ccount})",
                    key=f"citybtn-{cname}",
                    width="stretch",
                    on_click=set_city,
                    args=(cname,),
                )
        with city_cols[-1]:
            st.button(
                "All cities",
                key="citybtn-clear",
                width="stretch",
                on_click=set_city,
                args=("",),
            )

        # Quick skill pills
        g1, g2, g3 = st.columns([1.4, 1, 1])
        with g1:
            skill_options = [""] + [k for k, _ in skill_counts.most_common(40)]
            if st.session_state["jp_skill"] not in skill_options:
                st.session_state["jp_skill"] = ""
            skill_sel = st.selectbox(
                "Technology / skill",
                skill_options,
                key="jp_skill",
                format_func=lambda s: "All technologies" if not s else f"{s} ({skill_counts[s]})",
            )
        with g2:
            mode_sel = st.selectbox("Work mode", ["All", "Remote", "Onsite/Hybrid", "Unknown"])
        with g3:
            type_sel = st.selectbox("Job type", ["All", "Full-time", "Internship", "Contract", "Other"])

        matched = filter_jobs(
            all_jobs,
            search=search,
            city=city_input,
            skill=skill_sel,
            source=source_sel,
            work_mode=mode_sel,
            job_type=type_sel,
            sort_by=sort_by,
        )

        st.markdown(f"**{len(matched):,} matching listings**")
        if not matched:
            st.warning("No listings match your current filters. Clear city or skill to broaden your search.")
        else:
            page_size = 10
            total_pages = max(1, (len(matched) + page_size - 1) // page_size)
            page = max(1, min(total_pages, int(st.session_state["jp_page"])))
            start = (page - 1) * page_size
            end = min(len(matched), start + page_size)
            st.caption(f"Showing {start + 1}–{end} of {len(matched):,} (Page {page} of {total_pages})")
            for job in matched[start:end]:
                render_job_card(job)

            p1, p2, p3 = st.columns([1, 2, 1])
            with p1:
                st.button(
                    "← Previous",
                    disabled=page <= 1,
                    width="stretch",
                    on_click=set_page,
                    args=(page - 1,),
                )
            with p3:
                st.button(
                    "Next →",
                    disabled=page >= total_pages,
                    width="stretch",
                    on_click=set_page,
                    args=(page + 1,),
                )

    # ---- TAB 3: SKILLS ----
    with tab_skills:
        st.subheader("Top technologies in live listings")
        st.caption("Pick a technology below to view all matching job openings.")
        top_n = skill_counts.most_common(24)
        rows = [
            {"Skill": k, "Listings": v, "Share (%)": round(100 * v / len(all_jobs), 1)}
            for k, v in top_n
        ]
        if rows:
            df_sk = pd.DataFrame(rows)
            fig = px.bar(
                df_sk.sort_values("Listings"),
                x="Share (%)",
                y="Skill",
                orientation="h",
                color_discrete_sequence=["#0d9488"],
                hover_data=["Listings"],
                title=f"Skill mention share across {len(all_jobs):,} listings",
            )
            fig.update_layout(height=max(420, len(rows) * 26), margin=dict(l=10, r=16, t=42, b=10), yaxis_title="")
            st.plotly_chart(fig, width="stretch")

            chosen = st.selectbox(
                "Inspect jobs requiring:",
                [k for k, _ in top_n],
                format_func=lambda s: f"{s} ({skill_counts[s]} listings)",
            )
            sk_jobs = filter_jobs(all_jobs, skill=chosen)
            st.markdown(f"**{len(sk_jobs):,} listings mention {chosen}**")
            for job in sk_jobs[:15]:
                render_job_card(job)

    # ---- TAB 4: MARKET INSIGHTS ----
    with tab_insights:
        st.subheader("Automated observations")
        for sk, cnt in skill_counts.most_common(3):
            st.markdown(f"- **{sk}** is mentioned in **{round(100 * cnt / len(all_jobs), 1)}%** ({cnt}) of collected listings.")
        if city_counts:
            top_c, top_cn = city_counts.most_common(1)[0]
            st.markdown(f"- **{top_c}** accounts for **{round(100 * top_cn / len(all_jobs))}%** ({top_cn}) of listings.")

        st.subheader("Top hiring companies in this dataset")
        comp_df = pd.DataFrame(
            [{"Company": k, "Listings": v} for k, v in company_counts.most_common(12)]
        )
        if not comp_df.empty:
            fig_co = px.bar(
                comp_df.sort_values("Listings"),
                x="Listings",
                y="Company",
                orientation="h",
                color_discrete_sequence=["#0f766e"],
            )
            fig_co.update_layout(height=380, margin=dict(l=10, r=16, t=12, b=10), yaxis_title="")
            st.plotly_chart(fig_co, width="stretch")

        st.subheader("Advertised annual INR salary benchmarks")
        if len(inr_salaries) >= MIN_SAMPLE:
            st.metric("Median INR salary", format_inr_lakhs(median(inr_salaries)), f"From {len(inr_salaries)} INR salary listings")
        else:
            st.info(
                f"Only {len(inr_salaries)} listings in the active public feeds report explicit INR ranges "
                f"(minimum {MIN_SAMPLE} required for reliable medians). Enable Youth4work MCP for additional INR-denominated roles."
            )

    st.markdown(
        """
        <div class="jp-footer">
          <strong>Sources &amp; Attribution:</strong> Himalayas, Jobicy, and Remotive (plus Youth4work when enabled).
          JobPulse aggregates publicly listed openings and always links back to the original source for applications.
          Confirm availability directly at the original listing before applying.
        </div>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
