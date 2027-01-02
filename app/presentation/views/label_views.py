"""The Standards page's Labels dialog: a picture for each of the workspace's
labels, from the library or uploaded. Labels belong to standards, so whoever
manages those picks them; everyone sees them."""
import json

from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse, HttpResponseBadRequest
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_POST

from app.application.errors import NotFoundError
from app.application.label_pictures import LabelPictures
from app.application.marketplace_library import label_catalogue
from app.domain.label_pictures import PictureRejected
from app.domain.workspace_permissions import Permission
from app.infrastructure.label_picture_file import LabelPictureFile
from app.presentation.permission_guard import needs


def _pictures(request) -> LabelPictures:
    if not request.tenant:
        raise Http404
    return LabelPictures(request.tenant)


def _answer(request, template: str, pictures: LabelPictures, **context) -> HttpResponse:
    """Part of the dialog, with the table behind it told to show the change:
    the dialog stands outside the table, so the event is sent to it."""
    response = render(
        request, template, {"pictures": label_catalogue().pictured, "uploaded": pictures.uploaded(), **context}
    )
    response["HX-Trigger"] = json.dumps({"smart-table:reload": {"target": "[data-smart-table]"}})
    return response


def _whole_list(request, pictures: LabelPictures, **context) -> HttpResponse:
    """Every label: a picture added or removed is one all of them choose from."""
    return _answer(request, "partials/label_pictures.html", pictures, labels=pictures.labels(), **context)


@login_required
@require_GET
@needs(Permission.MANAGE_STANDARDS)
def label_pictures(request):
    response = _whole_list(request, _pictures(request))
    del response["HX-Trigger"]
    return response


@login_required
@require_POST
@needs(Permission.MANAGE_STANDARDS)
def choose_label_picture(request, pk):
    pictures = _pictures(request)
    try:
        if request.POST.get("uploaded"):
            label = pictures.choose_uploaded(pk, request.POST["uploaded"])
        else:
            label = pictures.choose(pk, request.POST.get("picture", ""))
    except NotFoundError:
        raise Http404
    except ValueError as error:
        return HttpResponseBadRequest(str(error))
    return _answer(request, "partials/label_picture_choice.html", pictures, label=label)


@login_required
@require_POST
@needs(Permission.MANAGE_STANDARDS)
def upload_label_picture(request, pk):
    pictures = _pictures(request)
    file = request.FILES.get("file")
    if file is None:
        return HttpResponseBadRequest("Choose a picture to upload.")
    try:
        pictures.upload(pk, file, request.user)
    except NotFoundError:
        raise Http404
    except PictureRejected as error:
        return _whole_list(request, pictures, open_label=pk, error=str(error))
    return _whole_list(request, pictures)


@login_required
@require_POST
@needs(Permission.MANAGE_STANDARDS)
def remove_label_picture(request, pk):
    pictures = _pictures(request)
    try:
        pictures.remove(pk)
    except NotFoundError:
        raise Http404
    return _whole_list(request, pictures)


@login_required
@require_GET
def uploaded_label_picture(request, pk):
    """Only for the workspace's people. It never changes: another picture has
    another address."""
    try:
        content = _pictures(request).content(pk)
    except (NotFoundError, FileNotFoundError):
        raise Http404
    response = HttpResponse(content, content_type=LabelPictureFile.CONTENT_TYPE)
    response["Cache-Control"] = "private, max-age=31536000, immutable"
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "sandbox; default-src 'none'"
    return response
