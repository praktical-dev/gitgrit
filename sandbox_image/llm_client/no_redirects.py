from __future__ import annotations

import urllib.request


class NoRedirects(urllib.request.HTTPRedirectHandler):
    """A redirect is an error: following one would hand the API key to
    whatever host it names."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None
