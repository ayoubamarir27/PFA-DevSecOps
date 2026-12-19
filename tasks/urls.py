from django.contrib.auth.views import LoginView, LogoutView
from django.urls import include, path
from rest_framework.routers import SimpleRouter

from . import views
from .api import TaskViewSet

router = SimpleRouter()
router.register("tasks", TaskViewSet, basename="task")

urlpatterns = [
    path("", views.home, name="home"),
    path("connexion/", LoginView.as_view(template_name="tasks/form.html",
                                        extra_context={"title": "Connexion"},
                                        redirect_authenticated_user=True), name="login"),
    path("inscription/", views.signup, name="signup"),
    path("deconnexion/", LogoutView.as_view(), name="logout"),
    path("taches/nouvelle/", views.edit, name="create"),
    path("taches/<int:pk>/", views.detail, name="detail"),
    path("taches/<int:pk>/modifier/", views.edit, name="edit"),
    path("taches/<int:pk>/supprimer/", views.delete, name="delete"),
    path("api/", include(router.urls)),
]
