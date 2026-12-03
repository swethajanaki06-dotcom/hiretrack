from django.contrib.auth.models import User
from rest_framework import serializers

from .models import Application, Company, Job, Resume


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = ["id", "username", "email", "password"]

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class CompanySerializer(serializers.ModelSerializer):
    class Meta:
        model = Company
        fields = ["id", "name", "website"]


class JobSerializer(serializers.ModelSerializer):
    company_name = serializers.CharField(source="company.name", read_only=True)

    class Meta:
        model = Job
        fields = [
            "id", "company", "company_name", "title", "description",
            "location", "link", "required_skills", "created_at",
        ]
        read_only_fields = ["created_at"]


class ApplicationSerializer(serializers.ModelSerializer):
    job_title = serializers.CharField(source="job.title", read_only=True)

    class Meta:
        model = Application
        fields = ["id", "job", "job_title", "status", "applied_date", "notes"]

    def validate_job(self, job):
        # A user can only create applications for their own jobs
        if job.user != self.context["request"].user:
            raise serializers.ValidationError("You can only use your own jobs.")
        return job


class ResumeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Resume
        fields = ["id", "file", "extracted_skills", "uploaded_at"]
        read_only_fields = ["extracted_skills", "uploaded_at"]