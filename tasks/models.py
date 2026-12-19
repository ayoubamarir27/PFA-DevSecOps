from django.conf import settings
from django.db import models
from django.utils import timezone


class Task(models.Model):
    class Status(models.TextChoices):
        TODO = "todo", "À faire"
        ACTIVE = "active", "En cours"
        DONE = "done", "Terminée"

    class Priority(models.TextChoices):
        LOW = "low", "Basse"
        NORMAL = "normal", "Normale"
        HIGH = "high", "Haute"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="tasks")
    title = models.CharField("Titre", max_length=150)
    description = models.TextField("Description", blank=True, max_length=4000)
    priority = models.CharField("Priorité", max_length=10, choices=Priority, default=Priority.NORMAL)
    status = models.CharField("Statut", max_length=10, choices=Status, default=Status.TODO)
    due_date = models.DateField("Échéance", blank=True, null=True)

    class Meta:
        ordering = ["-pk"]
        verbose_name = "tâche"

    @property
    def overdue(self):
        return self.due_date and self.due_date < timezone.localdate() and self.status != self.Status.DONE

    def __str__(self):
        return self.title
