from django.test import TestCase


class BrowserPolicyTests(TestCase):
    def test_public_pages_and_errors(self):
        for path in ("/", "/connexion/", "/inscription/", "/missing/"):
            with self.subTest(path=path):
                response = self.client.get(path)
                policy = response["Content-Security-Policy"]
                for directive in ("default-src 'self'", "object-src 'none'",
                                  "frame-ancestors 'none'", "form-action 'self'"):
                    self.assertIn(directive, policy)

    def test_csrf_cookie_and_form(self):
        response = self.client.get("/connexion/")
        self.assertTrue(response.cookies["csrftoken"]["httponly"])
        self.assertContains(response, 'name="csrfmiddlewaretoken"')

    def test_invalid_forms_escape_username_and_do_not_echo_password(self):
        from secrets import token_hex
        from django.utils.html import escape

        username = 'sample" & <name>'
        value = token_hex(18)
        for path in ("/connexion/", "/inscription/"):
            with self.subTest(path=path):
                response = self.client.post(path, {
                    "username": username, "password": value,
                    "password1": value, "password2": value,
                })
                self.assertContains(response, escape(username))
                self.assertFalse(value.encode() in response.content)
