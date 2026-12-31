from rest_framework import serializers
from .models import Job


class JobSerializer(serializers.ModelSerializer):
    company = serializers.CharField(source="company.name", default=None)
    company_website = serializers.CharField(source="company.website_url", default="")
    company_logo = serializers.SerializerMethodField()
    company_url = serializers.SerializerMethodField()
    company_about = serializers.SerializerMethodField()
    city = serializers.CharField(source="location.city", default=None)
    state = serializers.CharField(source="location.state", default=None)
    country = serializers.CharField(source="location.country", default="India")
    original_salary = serializers.SerializerMethodField()
    skills = serializers.StringRelatedField(many=True)
    data_type = serializers.CharField(source="dataset.data_type")

    def get_company_logo(self, obj):
        raw = obj.original or {}
        url = str(raw.get("companyLogo") or raw.get("company_logo") or "").strip()
        return url if url.startswith(("http://", "https://")) else ""

    def get_company_url(self, obj):
        return (obj.original or {}).get("companyUrl") or ""

    def get_company_about(self, obj):
        about = str((obj.original or {}).get("companyAbout") or "").strip()
        return "" if len(about) <= 3 else about

    def get_original_salary(self, obj):
        return str((obj.original or {}).get("display_salary") or "").strip()

    class Meta:
        model = Job
        exclude = ["fingerprint", "row_hash", "original", "dataset", "location"]
