"""API errors: every non-2xx body is `{"error": {"code", "message"}}`."""

import logging

from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler, set_rollback

logger = logging.getLogger(__name__)


class Invalid(exceptions.APIException):
    status_code = status.HTTP_400_BAD_REQUEST


class NotFound(exceptions.APIException):
    status_code = status.HTTP_404_NOT_FOUND


class Conflict(exceptions.APIException):
    status_code = status.HTTP_409_CONFLICT


CODES = {404: 'not_found', 409: 'conflict'}


def first_message(detail) -> str:
    """The first message of DRF's nested error detail, with the field it belongs to."""
    if isinstance(detail, dict):
        field, inner = next(iter(detail.items()))
        message = first_message(inner)
        return message if field == 'non_field_errors' else f'{field}: {message}'
    if isinstance(detail, list):
        return first_message(detail[0])
    return str(detail)


def handle_exception(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        logger.exception('Unhandled error in %s', context['request'].path, exc_info=exc)
        set_rollback()
        return Response({'error': {'code': 'internal', 'message': 'internal server error'}}, status=500)
    message = 'not found' if isinstance(exc, Http404) else first_message(exc.detail)
    response.data = {'error': {'code': CODES.get(response.status_code, 'invalid_request'), 'message': message}}
    return response
