from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from .forms import Filters, TaskForm
from .models import Task


def signup(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = UserCreationForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        form.save()
        messages.success(request, "Compte créé. Vous pouvez vous connecter.")
        return redirect("login")
    return render(request, "tasks/form.html", {"form": form, "title": "Créer un compte"})


@login_required
def home(request):
    tasks = request.user.tasks.all()
    stats = tasks.aggregate(
        total=Count("pk"),
        active=Count("pk", filter=Q(status=Task.Status.ACTIVE)),
        done=Count("pk", filter=Q(status=Task.Status.DONE)),
        late=Count("pk", filter=Q(due_date__lt=timezone.localdate()) & ~Q(status=Task.Status.DONE)),
    )
    filters = Filters(request.GET)
    results = filters.apply(tasks) if filters.is_valid() else tasks.none()
    return render(request, "tasks/home.html", {
        "stats": stats, "filters": filters,
        "page": Paginator(results, 10).get_page(request.GET.get("page")),
    })


@login_required
def detail(request, pk):
    task = get_object_or_404(request.user.tasks, pk=pk)
    return render(request, "tasks/detail.html", {"task": task})


@login_required
def edit(request, pk=None):
    task = get_object_or_404(request.user.tasks, pk=pk) if pk is not None else None
    form = TaskForm(request.POST if request.method == "POST" else None, instance=task)
    if form.is_valid():
        form.instance.owner = request.user
        saved = form.save()
        messages.success(request, "Tâche modifiée." if task else "Tâche créée.")
        return redirect("detail", pk=saved.pk)
    return render(request, "tasks/form.html", {
        "form": form, "title": "Modifier la tâche" if task else "Nouvelle tâche",
    })


@login_required
@require_http_methods(["GET", "POST"])
def delete(request, pk):
    task = get_object_or_404(request.user.tasks, pk=pk)
    if request.method == "POST":
        task.delete()
        messages.success(request, "Tâche supprimée.")
        return redirect("home")
    return render(request, "tasks/delete.html", {"task": task})
