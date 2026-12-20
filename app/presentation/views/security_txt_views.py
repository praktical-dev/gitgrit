from datetime import timedelta

from django.conf import settings
from django.http import HttpResponse
from django.utils import timezone
from django.views.decorators.http import require_GET

# RFC 9116 asks for an Expires under a year away, so a stale file is noticed.
# The file is built on each request from settings, so it never goes stale:
# a rolling date half a year ahead keeps it valid without a yearly chore.
EXPIRES_AFTER = timedelta(days=180)

POLICY = "https://github.com/praktical-dev/gitgrit/blob/main/SECURITY.md"


@require_GET
def security_txt(request):
    """/.well-known/security.txt: where to report a security problem (RFC 9116). Unauthenticated."""
    expires = (timezone.now() + EXPIRES_AFTER).replace(microsecond=0)
    lines = [f"Contact: {contact}" for contact in settings.GITGRIT_SECURITY_CONTACTS]
    lines += [
        f"Expires: {expires.strftime('%Y-%m-%dT%H:%M:%SZ')}",
        f"Policy: {POLICY}",
        "Preferred-Languages: en",
        f"Canonical: {request.build_absolute_uri()}",
    ]
    response = HttpResponse("\n".join(lines) + "\n", content_type="text/plain; charset=utf-8")
    response["Cache-Control"] = "public, max-age=86400"
    return response
