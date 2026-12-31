"""Query parameter validation and filtering, shared by the job list and analytics."""
from django import forms
from django.db.models import Q
from rest_framework.exceptions import ValidationError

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


class Params(forms.Form):
    search = forms.CharField(required=False, max_length=100)
    role = forms.CharField(required=False, max_length=100)
    skill = forms.CharField(required=False, max_length=100)
    company = forms.CharField(required=False, max_length=200)
    source = forms.CharField(required=False, max_length=100)
    city = forms.CharField(required=False, max_length=100)
    state = forms.CharField(required=False, max_length=100)
    experience = forms.DecimalField(required=False, min_value=0, max_value=60)
    work_mode = forms.ChoiceField(required=False, choices=[(v, v) for v in ["Remote", "Hybrid", "Onsite", "Unknown"]])
    job_type = forms.ChoiceField(required=False, choices=[(v, v) for v in ["Full-time", "Internship", "Contract", "Other"]])
    min_salary = forms.DecimalField(required=False, min_value=0)
    max_salary = forms.DecimalField(required=False, min_value=0)
    from_date = forms.DateField(required=False)
    to_date = forms.DateField(required=False)
    ordering = forms.ChoiceField(required=False, choices=[("newest", "newest"), ("salary_high", "salary_high"), ("company", "company")])


def filter_jobs(queryset, query):
    form = Params(query)
    if not form.is_valid():
        raise ValidationError(form.errors)
    p = form.cleaned_data
    if p["search"]:
        text = p["search"]
        ids = queryset.filter(Q(title__icontains=text) | Q(description__icontains=text)
                              | Q(skills__name__icontains=text) | Q(company__name__icontains=text)).values("id")
        queryset = queryset.filter(id__in=ids)
    if p["skill"]:
        ids = queryset.filter(skills__name__iexact=p["skill"]).values("id")
        queryset = queryset.filter(id__in=ids)
    if p["city"]:
        city_val = p["city"].strip()
        lower = city_val.lower()
        if lower == "__unknown__":
            queryset = queryset.filter(Q(location=None) | Q(location__city=""))
        elif lower == "remote":
            queryset = queryset.filter(Q(location__city__icontains="remote") | Q(work_mode="Remote"))
        else:
            terms = CITY_ALIASES.get(lower, [city_val])
            q = Q()
            for term in terms:
                q |= Q(location__city__icontains=term)
            queryset = queryset.filter(q)
    lookups = {"role": "title__icontains", "company": "company__name__iexact",
               "source": "source_name__iexact",
               "state": "location__state__icontains", "work_mode": "work_mode", "job_type": "job_type",
               "from_date": "posted_date__gte", "to_date": "posted_date__lte",
               # salary ranges that overlap what the user asked for
               "min_salary": "salary_max_inr__gte", "max_salary": "salary_min_inr__lte"}
    for name, lookup in lookups.items():
        if p[name] not in (None, ""):
            queryset = queryset.filter(**{lookup: p[name]})
    years = p["experience"]
    if years is not None:
        queryset = queryset.exclude(experience_min_years=None, experience_max_years=None).filter(
            Q(experience_min_years=None) | Q(experience_min_years__lte=years),
            Q(experience_max_years=None) | Q(experience_max_years__gte=years))
    ordering = p["ordering"]
    if ordering == "salary_high":
        queryset = queryset.order_by("-salary_max_inr", "-salary_min_inr", "-posted_date", "id")
    elif ordering == "company":
        queryset = queryset.order_by("company__name", "-posted_date", "id")
    elif ordering == "newest":
        queryset = queryset.order_by("-posted_date", "id")
    return queryset
