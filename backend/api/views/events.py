from django.db.models import Q
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from api.domain import tasks
from api.models import EventKind, TaskEvent
from api.serializers.events import TaskEventSerializer
from api.serializers.tasks import TaskSerializer
from api.views import params
from core.errors import Invalid

MAX_LIMIT = 500


@api_view(['GET'])
def event_list(req: Request):
    """Newest first. The cursor is the id of the last event of the previous page."""
    events = params.period(req).events()
    if kinds := req.query_params.get('kind'):
        kinds = kinds.split(',')
        if not set(kinds) <= set(EventKind.values):
            raise Invalid(f'kind must be a list of {", ".join(EventKind.values)}')
        events = events.filter(kind__in=kinds)
    if (todo_id := params.integer(req, 'todo_id')) is not None:
        events = events.filter(todo_id=todo_id)
    if params.boolean(req, 'exclude_reopened', False):
        events = events.active()
    if (cursor := params.integer(req, 'cursor')) is not None:
        last = TaskEvent.objects.filter(pk=cursor).first()
        if last is None:
            raise Invalid('unknown cursor')
        events = events.filter(Q(at__lt=last.at) | Q(at=last.at, id__lt=last.id))
    limit = params.integer(req, 'limit')
    limit = 100 if limit is None else limit
    if not 1 <= limit <= MAX_LIMIT:
        raise Invalid(f'limit must be 1-{MAX_LIMIT}')

    found = list(events.order_by('-at', '-id')[: limit + 1])
    page = found[:limit]
    next_cursor = str(page[-1].id) if len(found) > limit else None
    return Response({'items': TaskEventSerializer(page, many=True).data, 'next_cursor': next_cursor})


@api_view(['POST'])
def event_reopen(req: Request, event_id: int):
    return Response(TaskSerializer(tasks.reopen_event(event_id)).data)
