from django.conf import settings
from rest_framework.pagination import PageNumberPagination


class Pages(PageNumberPagination):
    page_size = settings.PAGE_SIZE_DEFAULT
    page_size_query_param = "page_size"
    max_page_size = settings.PAGE_SIZE_MAX
