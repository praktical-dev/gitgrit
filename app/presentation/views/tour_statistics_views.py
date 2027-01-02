"""The admin dashboard's Guided tour section (superusers): who took the tours
and how it went. Loads when opened; the period swaps it in place over HTMX."""
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render

from app.presentation.tours import TourStatisticsSection
from app.presentation.tours.statistics_period import StatisticsPeriod


@login_required
def admin_tours(request):
    if not request.user.is_superuser:
        raise PermissionDenied()
    section = TourStatisticsSection(StatisticsPeriod.parse(request.GET.get("period")))
    return render(request, "partials/tour_statistics.html", {"section": section})
