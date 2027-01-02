import json

from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_POST

from app.application.errors import NotFoundError
from app.application.label_pictures import LabelPictures
from app.application.marketplace_library import label_catalogue


@login_required
@require_GET
def label_pictures(request):
    """The workspace's labels, each with the pictures to choose from: the body
    of the Standards page's Labels dialog."""
    if not request.tenant:
        raise Http404
    labels = LabelPictures(request.tenant).labels()
    return render(request, "partials/label_pictures.html", {"labels": labels, "pictures": label_catalogue().pictured})


@login_required
@require_POST
def choose_label_picture(request, pk):
    """Answers with the label's row, and has the page's table show it too."""
    if not request.tenant:
        raise Http404
    try:
        label = LabelPictures(request.tenant).choose(pk, request.POST.get("picture", ""))
    except NotFoundError:
        raise Http404
    except ValueError as error:
        return HttpResponseBadRequest(str(error))
    response = render(
        request, "partials/label_picture_choice.html", {"label": label, "pictures": label_catalogue().pictured}
    )
    # The dialog stands outside the table, so the event is sent to it.
    response["HX-Trigger"] = json.dumps({"smart-table:reload": {"target": "[data-smart-table]"}})
    return response
