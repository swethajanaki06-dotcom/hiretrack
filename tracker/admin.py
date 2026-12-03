from django.contrib import admin
from .models import Company, Job, Application, StatusHistory, Resume

admin.site.register([Company, Job, Application, StatusHistory, Resume])