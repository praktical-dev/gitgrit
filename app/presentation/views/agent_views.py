from urllib.parse import urlparse

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.http import require_GET

from app.application.cli_sign_in import has_signed_in_cli

# The instance the command line talks to when told nothing else.
DEFAULT_HOST = "app.gitgrit.dev"


@login_required
@require_GET
def connect_agent(request):
    """How to let a coding agent use GitGrit: through the command line."""
    host = urlparse(settings.SITE_URL).netloc
    return render(
        request,
        "pages/connect_agent.html",
        {
            "signed_in": has_signed_in_cli(request.user),
            "other_host": host if host != DEFAULT_HOST else "",
        },
    )
