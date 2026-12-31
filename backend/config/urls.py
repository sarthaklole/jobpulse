from django.contrib import admin
from django.urls import path
from jobs import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/jobs/", views.JobList.as_view()),
    path("api/jobs/<int:pk>/", views.JobDetail.as_view()),
    path("api/analytics/summary/", views.summary),
    path("api/analytics/skills/", views.skills),
    path("api/analytics/salaries/", views.salaries),
    path("api/analytics/locations/", views.locations),
    path("api/analytics/companies/", views.companies),
    path("api/analytics/insights/", views.insights),
]
