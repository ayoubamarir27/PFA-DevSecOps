from rest_framework import serializers, viewsets

from .forms import Filters, TaskForm
from .models import Task


class TaskSerializer(serializers.ModelSerializer):
    class Meta:
        model = Task
        fields = ("id", *TaskForm.Meta.fields)
        read_only_fields = ("id",)


class TaskViewSet(viewsets.ModelViewSet):
    serializer_class = TaskSerializer

    def get_queryset(self):
        tasks = self.request.user.tasks.all()
        if self.action != "list":
            return tasks
        filters = Filters(self.request.query_params)
        if not filters.is_valid():
            raise serializers.ValidationError(filters.errors)
        return filters.apply(tasks)

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)
