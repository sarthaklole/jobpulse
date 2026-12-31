from django.contrib import admin
from .models import CollectionRun, Company, Dataset, Job, JobSkill, Location, Skill


class JobSkillInline(admin.TabularInline):
    model = JobSkill


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = ["title", "company", "location", "salary_min_inr", "source_url"]
    search_fields = ["title"]
    list_filter = ["work_mode", "job_type", "source_name"]
    inlines = [JobSkillInline]


admin.site.register([Company, Location, Skill, Dataset])


@admin.register(CollectionRun)
class CollectionRunAdmin(admin.ModelAdmin):
    list_display = ["source_name", "started_at", "status", "received_count", "created_count",
                    "updated_count", "skipped_count", "rejected_count"]
