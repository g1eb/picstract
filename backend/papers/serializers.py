from rest_framework import serializers

from .models import Job


class JobSerializer(serializers.ModelSerializer):
    paper_slug = serializers.SlugRelatedField(source="paper", slug_field="slug", read_only=True)

    class Meta:
        model = Job
        fields = ["id", "status", "paper_slug", "error_code", "error_message", "created_at"]
        read_only_fields = fields
