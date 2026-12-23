from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from api.domain import tasks
from api.serializers.fields import MoveInput
from api.serializers.tasks import TaskCreate, TaskPatch, TaskSerializer
from api.views import params
from api.views.common import read_body


@api_view(['GET', 'POST'])
def task_list(req: Request):
    if req.method == 'GET':
        found = tasks.list_all(params.boolean(req, 'done', None))
        return Response(TaskSerializer(found, many=True).data)
    task = tasks.create_task(**read_body(TaskCreate, req))
    return Response(TaskSerializer(task).data, status=201)


@api_view(['PATCH', 'DELETE'])
def task_detail(req: Request, task_id: int):
    if req.method == 'DELETE':
        tasks.delete_task(task_id)
        return Response(status=204)
    task = tasks.update_task(task_id, read_body(TaskPatch, req, partial=True), params.time_zone(req))
    return Response(TaskSerializer(task).data)


@api_view(['POST'])
def task_toggle(req: Request, task_id: int):
    return Response(TaskSerializer(tasks.toggle_task(task_id, params.time_zone(req))).data)


@api_view(['POST'])
def task_move(req: Request, task_id: int):
    return Response(TaskSerializer(tasks.move_task(task_id, **read_body(MoveInput, req))).data)
