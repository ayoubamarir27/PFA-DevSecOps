import secrets
from datetime import timedelta
from urllib.request import urlopen

from django.contrib.auth.models import User
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Task


class LocalServerTests(StaticLiveServerTestCase):
    def test_login_and_assets(self):
        for path in ("/connexion/", "/static/tasks/style.css", "/static/tasks/app.js"):
            # URL locale du serveur Django de test, chemins fixes.
            with urlopen(self.live_server_url + path, timeout=5) as response:  # nosec B310
                self.assertEqual(response.status, 200)
                self.assertTrue(response.read())
                
class SecureTaskTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice")
        cls.bob = User.objects.create_user("bob")
        cls.private = cls.bob.tasks.create(title="Confidentiel")
        cls.data = {"title": "Rapport", "priority": "high", "status": "active",
                    "owner": cls.bob.pk}

    def setUp(self):
        self.client.force_login(self.alice)
        self.api = APIClient()
        self.api.force_login(self.alice)

    def test_authentication(self):
        client = Client()
        password = secrets.token_urlsafe(24)
        self.assertRedirects(client.get("/"), "/connexion/?next=/")
        self.assertEqual(client.get("/inscription/").status_code, 200)
        response = client.post("/inscription/", {
            "username": "lea", "password1": password, "password2": password, "is_staff": True,
        })
        self.assertRedirects(response, "/connexion/")
        user = User.objects.get(username="lea")
        self.assertFalse(user.is_staff)
        self.assertTrue(user.check_password(password))
        self.assertRedirects(client.post("/connexion/", {"username": "lea", "password": password}), "/")
        self.assertEqual(client.get("/deconnexion/").status_code, 405)
        self.assertRedirects(client.post("/deconnexion/"), "/connexion/")
        self.assertEqual(client.get("/").status_code, 302)

    def test_web_crud(self):
        self.assertEqual(self.client.get(reverse("create")).status_code, 200)
        response = self.client.post(reverse("create"), self.data)
        task = self.alice.tasks.get()
        self.assertRedirects(response, reverse("detail", args=[task.pk]))
        response = self.client.post(reverse("edit", args=[task.pk]),
                                    dict(self.data, title="<script>alert(1)</script>"), follow=True)
        self.assertContains(response, "&lt;script&gt;")
        url = reverse("delete", args=[task.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertTrue(self.alice.tasks.exists())
        self.assertRedirects(self.client.post(url), "/")
        self.assertFalse(self.alice.tasks.exists())

    def test_web_isolation(self):
        self.assertNotContains(self.client.get("/"), self.private.title)
        for name in ("detail", "edit", "delete"):
            url = reverse(name, args=[self.private.pk])
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.post(url, self.data).status_code, 404)
        self.private.refresh_from_db()
        self.assertEqual(self.private.title, "Confidentiel")

    def test_filters_and_statistics(self):
        yesterday = timezone.localdate() - timedelta(days=1)
        self.alice.tasks.create(title="Dossier", description="Rapport", due_date=yesterday)
        self.alice.tasks.create(title="Archive", status="done", due_date=yesterday)
        query = {"q": "rapport", "status": "todo", "priority": "normal"}
        response = self.client.get("/", query)
        self.assertEqual(response.context["stats"], {"total": 2, "late": 1, "active": 0, "done": 1})
        self.assertContains(response, "Dossier")
        self.assertNotContains(response, "Archive")
        self.assertEqual([t["title"] for t in self.api.get("/api/tasks/", query).data], ["Dossier"])

    def test_validation(self):
        for field, value in (("title", "  "), ("title", "x"*151), ("description", "x"*4001),
                             ("status", "invalid"), ("priority", "invalid"), ("due_date", "2026-02-30")):
            with self.subTest(field=field):
                data = {**self.data, field: value}
                self.assertIn(field, self.client.post(reverse("create"), data).context["form"].errors)
                response = self.api.post("/api/tasks/", data, format="json")
                self.assertEqual(response.status_code, 400)
                self.assertIn(field, response.data)
        self.assertFalse(self.alice.tasks.exists())

    def test_api_crud(self):
        result = self.api.post("/api/tasks/", self.data, format="json")
        self.assertEqual(result.status_code, 201)
        task = self.alice.tasks.get()
        url = reverse("task-detail", args=[task.pk])
        self.assertEqual(self.api.get(url).data["title"], "Rapport")
        self.assertEqual(self.api.put(url, dict(self.data, title="Version 2")).status_code, 200)
        self.assertEqual(self.api.patch(url, {"status": "done"}).status_code, 200)
        task.refresh_from_db()
        self.assertEqual((task.owner, task.title, task.status), (self.alice, "Version 2", "done"))
        self.assertEqual(self.api.delete(url).status_code, 204)
        self.assertFalse(Task.objects.filter(pk=task.pk).exists())

    def test_api_isolation(self):
        self.assertEqual(APIClient().get("/api/tasks/").status_code, 403)
        self.assertEqual(self.api.get("/api/tasks/").data, [])
        url = reverse("task-detail", args=[self.private.pk])
        for method in ("get", "patch", "put", "delete"):
            self.assertEqual(getattr(self.api, method)(url, self.data).status_code, 404)
        self.private.refresh_from_db()
        self.assertEqual(self.private.owner, self.bob)

    def test_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.alice)
        for url in (reverse("create"), "/api/tasks/", reverse("logout")):
            self.assertEqual(client.post(url, self.data).status_code, 403)
        client.get("/")
        response = client.post("/api/tasks/", self.data, HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value)
        self.assertEqual(response.status_code, 201)

    def test_admin(self):
        self.assertEqual(self.client.get("/admin/").status_code, 302)
        self.alice.is_staff = self.alice.is_superuser = True
        self.alice.save()
        self.assertNotContains(self.client.get("/admin/tasks/task/"), self.private.title)
        response = self.client.post("/admin/tasks/task/add/", self.data)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.alice.tasks.get().title, "Rapport")
