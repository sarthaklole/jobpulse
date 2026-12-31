from django.db import models


class Company(models.Model):
    name = models.CharField(max_length=200, unique=True)
    industry = models.CharField(max_length=100, blank=True)
    website_url = models.URLField(blank=True)

    def __str__(self):
        return self.name


class Location(models.Model):
    city = models.CharField(max_length=100, blank=True)  # "" means unknown
    state = models.CharField(max_length=100, blank=True)
    country = models.CharField(max_length=100, default="India")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["city", "state", "country"], name="unique_location")]

    def __str__(self):
        return self.city or "Unknown"


class Skill(models.Model):
    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.name


class Dataset(models.Model):
    """Provenance: where the data came from (PRD 7.2)."""
    source_name = models.CharField(max_length=200, unique=True)
    source_reference = models.CharField(max_length=500)
    collection_date = models.DateField()
    imported_at = models.DateTimeField(auto_now=True)
    coverage = models.CharField(max_length=200)
    period = models.CharField(max_length=100)
    licence = models.CharField(max_length=300)
    data_type = models.CharField(max_length=30)  # sample / historical / recent


class Job(models.Model):
    fingerprint = models.CharField(max_length=64, unique=True)  # duplicate detection
    row_hash = models.CharField(max_length=64)                  # change detection
    source_id = models.CharField(max_length=100, blank=True)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    company = models.ForeignKey(Company, null=True, blank=True, on_delete=models.SET_NULL)
    location = models.ForeignKey(Location, null=True, blank=True, on_delete=models.SET_NULL)
    salary_min_inr = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    salary_max_inr = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    salary_period = models.CharField(max_length=10, blank=True)  # "annual" once normalised
    experience_min_years = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    experience_max_years = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    job_type = models.CharField(max_length=20, blank=True)
    work_mode = models.CharField(max_length=20, default="Unknown")
    posted_date = models.DateField(null=True, blank=True)
    source_name = models.CharField(max_length=200)
    source_url = models.URLField(max_length=500, null=True, blank=True)
    collected_at = models.DateTimeField()
    is_historical = models.BooleanField(default=True)
    original = models.JSONField(default=dict)  # raw CSV row, for auditing
    dataset = models.ForeignKey(Dataset, on_delete=models.CASCADE)
    skills = models.ManyToManyField(Skill, through="JobSkill", blank=True)

    class Meta:
        ordering = ["-posted_date", "id"]

    def __str__(self):
        return self.title


class JobSkill(models.Model):
    job = models.ForeignKey(Job, on_delete=models.CASCADE)
    skill = models.ForeignKey(Skill, on_delete=models.CASCADE)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["job", "skill"], name="unique_job_skill")]


class CollectionRun(models.Model):
    source_name = models.CharField(max_length=200)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=10, default="running")
    queries = models.JSONField(default=list)
    received_count = models.IntegerField(default=0)
    created_count = models.IntegerField(default=0)
    updated_count = models.IntegerField(default=0)
    skipped_count = models.IntegerField(default=0)
    rejected_count = models.IntegerField(default=0)
    error_summary = models.TextField(blank=True)

    class Meta:
        ordering = ["-started_at"]
        constraints = [models.UniqueConstraint(fields=["status"], condition=models.Q(status="running"),
                                               name="one_running_collection")]
