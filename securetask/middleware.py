"""Browser policy for SecureTask pages and error responses."""

POLICY = (
    "default-src 'self'; script-src 'self'; style-src 'self'; "
    "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
)


def content_security_policy(get_response):
    def middleware(request):
        response = get_response(request)
        # Admin and DRF own their templates and use inline resources.
        if not request.path_info.startswith(("/admin/", "/api/")):
            response.setdefault("Content-Security-Policy", POLICY)
        return response

    return middleware
