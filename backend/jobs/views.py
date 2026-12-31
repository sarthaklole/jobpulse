from statistics import median

from django.db.models import Count
from rest_framework import generics
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .filters import filter_jobs
from .models import CollectionRun, Dataset, Job, JobSkill
from .serializers import JobSerializer

MIN_SAMPLE = 5  # fewer records than this is "insufficient"
BASE = Job.objects.select_related("company", "location", "dataset").prefetch_related("skills")


class JobList(generics.ListAPIView):
    serializer_class = JobSerializer

    def get_queryset(self):
        return filter_jobs(BASE.all(), self.request.query_params)


class JobDetail(generics.RetrieveAPIView):
    queryset = BASE
    serializer_class = JobSerializer


def selected(request):
    return filter_jobs(Job.objects.all(), request.query_params)


def top_skills(jobs, limit=20):
    total = jobs.count()
    if not total:
        return []
    rows = (JobSkill.objects.filter(job__in=jobs).values("skill__name")
            .annotate(count=Count("job", distinct=True)).order_by("-count", "skill__name")[:limit])
    return [{"skill": r["skill__name"], "count": r["count"],
             "percentage": round(100 * r["count"] / total, 1)} for r in rows]


def city_counts(jobs, limit=15):
    rows = (jobs.values("location__city", "location__state", "location__country")
            .annotate(count=Count("id")).order_by("-count", "location__city"))
    grouped = {}
    for r in rows:
        city = r["location__city"] or "Unknown"
        entry = grouped.setdefault(city, {"city": city, "state": r["location__state"] or "",
                                          "country": r["location__country"] or "", "count": 0})
        entry["count"] += r["count"]
    return sorted(grouped.values(), key=lambda x: (-x["count"], x["city"]))[:limit]


def midpoints(jobs):
    """One comparable annual figure per listing; needs both ends of the range."""
    rows = jobs.filter(salary_period="annual", salary_min_inr__isnull=False, salary_max_inr__isnull=False)
    return [(float(a + b) / 2, a, b, city, title) for a, b, city, title in
            rows.values_list("salary_min_inr", "salary_max_inr", "location__city", "title")]


def salary_groups(rows, index):
    groups = {}
    for row in rows:
        groups.setdefault(row[index] or "Unknown", []).append(row)
    result = []
    for name, items in groups.items():
        enough = len(items) >= MIN_SAMPLE
        result.append({"name": name, "records_used": len(items), "sufficient": enough,
                       "median": median(i[0] for i in items) if enough else None,
                       "lowest": min(i[1] for i in items) if enough else None,
                       "highest": max(i[2] for i in items) if enough else None})
    return sorted(result, key=lambda g: -g["records_used"])


@api_view(["GET"])
def summary(request):
    jobs = selected(request)
    pay = midpoints(jobs)
    skill = top_skills(jobs, 1)
    datasets = list(Dataset.objects.values())
    sources = list(jobs.values("source_name").annotate(count=Count("id")).order_by("-count", "source_name"))
    return Response({
        "total_listings": jobs.count(),
        "companies_represented": jobs.exclude(company=None).values("company").distinct().count(),
        "cities_represented": jobs.exclude(location__city="").exclude(location=None).values("location__city").distinct().count(),
        "remote_listings": jobs.filter(work_mode="Remote").count(),
        "salary_records_used": len(pay),
        "median_advertised_salary_inr": median(p[0] for p in pay) if len(pay) >= MIN_SAMPLE else None,
        "top_skill": skill[0] if skill else None,
        "sources": [{"name": s["source_name"], "count": s["count"]} for s in sources],
        "dataset_last_updated": max((d["collection_date"] for d in datasets), default=None),
        "datasets": datasets,
        "last_successful_collection": CollectionRun.objects.filter(status__in=["success", "partial"])
        .values_list("finished_at", flat=True).first(),
    })


@api_view(["GET"])
def skills(request):
    jobs = selected(request)
    return Response({"records_used": jobs.count(), "results": top_skills(jobs)})


@api_view(["GET"])
def salaries(request):
    jobs = selected(request)
    pay = midpoints(jobs)
    return Response({"records_used": len(pay), "records_matched": jobs.count(), "minimum_sample": MIN_SAMPLE,
                     "by_city": salary_groups(pay, 3), "by_role": salary_groups(pay, 4)})


@api_view(["GET"])
def locations(request):
    jobs = selected(request)
    try:
        limit = min(100, max(1, int(request.query_params.get("limit", 25))))
    except (TypeError, ValueError):
        limit = 25
    return Response({"records_used": jobs.count(), "results": city_counts(jobs, limit=limit)})


@api_view(["GET"])
def companies(request):
    jobs = selected(request)
    rows = (jobs.exclude(company=None).values("company__name")
            .annotate(count=Count("id")).order_by("-count", "company__name")[:10])
    return Response({"records_used": jobs.count(),
                     "results": [{"company": r["company__name"], "count": r["count"]} for r in rows]})


@api_view(["GET"])
def insights(request):
    jobs = selected(request)
    total = jobs.count()
    if total < MIN_SAMPLE:
        return Response({"records_used": total, "results": [],
                         "limitation": f"Only {total} matching listings; too few for observations."})
    p = request.query_params
    scope = " ".join(filter(None, [p.get("role") or p.get("search"), "listings", p.get("city") and f"in {p['city']}"]))
    found = [f"{s['skill']} is mentioned in {s['percentage']}% of the {total} selected {scope}."
             for s in top_skills(jobs, 3)]
    known = [c for c in city_counts(jobs) if c["city"] != "Unknown"]
    if known and not p.get("city"):
        top = known[0]
        found.append(f"{top['city']} accounts for {round(100 * top['count'] / total)}% of the {total} {scope} in this dataset.")
    pay = [g for g in salary_groups(midpoints(jobs), 3) if g["sufficient"] and g["name"] != "Unknown"]
    pay.sort(key=lambda g: -g["median"])
    if len(pay) > 1 and pay[0]["median"] > pay[-1]["median"]:
        a, b = pay[0], pay[-1]
        found.append(f"Median advertised salary is higher in {a['name']} (Rs {a['median']:,.0f}, {a['records_used']} records) "
                     f"than {b['name']} (Rs {b['median']:,.0f}, {b['records_used']} records).")
    return Response({"records_used": total, "results": found, "limitation": None})
