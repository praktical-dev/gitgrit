from django.conf import settings


class SearchIndexingMiddleware:
    """Keep this instance out of search engines unless it is meant to be found.

    Every response carries ``X-Robots-Tag: noindex, nofollow`` unless
    GITGRIT_SEARCH_INDEXING is on. Only app.gitgrit.dev turns it on: a staging
    copy or a company's self-hosted GitGrit is never something to find in Google.
    A header rather than robots.txt, because a crawler has to fetch a page to
    learn it may not index it.
    """

    HEADER = "X-Robots-Tag"
    VALUE = "noindex, nofollow"

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if not settings.SEARCH_INDEXING:
            response[self.HEADER] = self.VALUE
        return response
