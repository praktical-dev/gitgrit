"""The guided tour of a workspace (app.domain.tours): where the member is in
it, moving on, ending it and taking it again. The script in
app/static/app/tour/ calls all but the last in place. What it tells about the
time spent, and what the member thought, is for the statistics (TourRun)."""
import math

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect
from django.views.decorators.http import require_GET, require_POST

from app.application.tours import MemberTour, TourOpinion
from app.domain.tours import StopReason
from app.presentation.tours import TourGuide


def _answer(request, page: str) -> JsonResponse:
    guide = TourGuide.of(request.membership)
    return JsonResponse({"tour": guide.on(page) if guide else None})


def _seconds(request) -> float:
    """The time the script says was spent; nothing when it makes no sense."""
    try:
        seconds = float(request.POST.get("seconds", ""))
    except ValueError:
        return 0
    return seconds if math.isfinite(seconds) and seconds > 0 else 0


@login_required
@require_GET
def tour_state(request):
    return _answer(request, request.GET.get("page", ""))


@login_required
@require_POST
def move_on_in_tour(request):
    if request.membership:
        after = MemberTour(request.membership).move_on_from(request.POST.get("step", ""), _seconds(request))
        rating, comment = request.POST.get("rating", ""), request.POST.get("comment", "")
        if after.closed_run and (rating or comment.strip()):
            TourOpinion(after.closed_run).rate(rating, comment)
        request.membership.refresh_from_db()
    return _answer(request, request.POST.get("page", ""))


@login_required
@require_POST
def spend_time_on_tour(request):
    """The script tells how long a step was in view, when the page is left."""
    if request.membership:
        MemberTour(request.membership).spent(request.POST.get("step", ""), _seconds(request))
    return HttpResponse(status=204)


@login_required
@require_POST
def end_tour(request):
    """Answers with what to ask whoever stopped: why."""
    answer = {"tour": None}
    if request.membership:
        member_tour = MemberTour(request.membership)
        member_tour.end(_seconds(request))
        if member_tour.closed_run:
            answer["ask"] = {
                "run": str(member_tour.closed_run.pk),
                "reasons": [{"value": reason.value, "label": reason.label} for reason in StopReason],
            }
    return JsonResponse(answer)


@login_required
@require_POST
def explain_ending_tour(request):
    opinion = TourOpinion.on(request.user, request.POST.get("run", ""))
    if opinion:
        opinion.explain(request.POST.get("reason", ""), request.POST.get("comment", ""))
    return HttpResponse(status=204)


@login_required
@require_POST
def take_tour(request):
    """From the profile menu or the dashboard, where every tour starts."""
    if request.membership:
        MemberTour(request.membership).start_again()
    return redirect("dashboard")
