"""The guided tour of a workspace (app.domain.tours): where the member is in
it, moving on, ending it and taking it again. The script in
app/static/app/tour/ calls the first three in place."""
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import redirect
from django.views.decorators.http import require_GET, require_POST

from app.application.tours import MemberTour
from app.presentation.tours import TourGuide


def _answer(request, page: str) -> JsonResponse:
    guide = TourGuide.of(request.membership)
    return JsonResponse({"tour": guide.on(page) if guide else None})


@login_required
@require_GET
def tour_state(request):
    return _answer(request, request.GET.get("page", ""))


@login_required
@require_POST
def move_on_in_tour(request):
    if request.membership:
        MemberTour(request.membership).move_on_from(request.POST.get("step", ""))
        request.membership.refresh_from_db()
    return _answer(request, request.POST.get("page", ""))


@login_required
@require_POST
def end_tour(request):
    if request.membership:
        MemberTour(request.membership).end()
    return JsonResponse({"tour": None})


@login_required
@require_POST
def take_tour(request):
    """From the profile menu or the dashboard: the tour from its start."""
    if request.membership:
        MemberTour(request.membership).start_again()
        guide = TourGuide.of(request.membership)
        if guide:
            return redirect(guide.url)
    return redirect("dashboard")
