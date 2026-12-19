from django import forms
from django.db.models import Q

from .models import Task


class TaskForm(forms.ModelForm):
    class Meta:
        model = Task
        fields = ("title", "description", "priority", "status", "due_date")
        widgets = {
            "due_date": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "description": forms.Textarea(attrs={"rows": 5}),
        }


class Filters(forms.Form):
    q = forms.CharField(label="Recherche", required=False, max_length=150,
                        widget=forms.TextInput(attrs={"placeholder": "Titre ou description…"}))
    status = forms.ChoiceField(label="Statut", required=False,
                               choices=[("", "Tous les statuts"), *Task.Status.choices])
    priority = forms.ChoiceField(label="Priorité", required=False,
                                 choices=[("", "Toutes les priorités"), *Task.Priority.choices])

    def apply(self, tasks):
        data = self.cleaned_data
        for key in ("priority", "status"):
            if data[key]:
                tasks = tasks.filter(**{key: data[key]})
        if query := data["q"]:
            tasks = tasks.filter(Q(title__icontains=query) | Q(description__icontains=query))
        return tasks
