from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from api.domain import reports
from api.serializers.fields import UTCDateTimeField
from api.serializers.tasks import TaskSerializer
from api.views import params


@api_view(['GET'])
def summary(req: Request):
    return Response(reports.summary(params.period(req)))


@api_view(['GET'])
def timeseries(req: Request):
    bucket = params.one_of(req, 'bucket', ('day', 'week', 'month'), 'day')
    return Response(reports.timeseries(params.period(req), bucket))


@api_view(['GET'])
def per_workspace(req: Request):
    return Response(reports.per_workspace(params.period(req)))


@api_view(['GET'])
def overdue(req: Request):
    rows = reports.overdue(params.period(req))
    return Response([{'todo': TaskSerializer(task).data, 'days_overdue': days} for task, days in rows])


@api_view(['GET'])
def recurring(req: Request):
    rows = reports.recurring(params.period(req))
    for row in rows:
        if row['last_completed_at']:
            row['last_completed_at'] = UTCDateTimeField().to_representation(row['last_completed_at'])
    return Response(rows)
