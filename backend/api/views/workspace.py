from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from api.domain import tasks, workspaces
from api.serializers.fields import MoveInput
from api.serializers.tasks import TaskSerializer
from api.serializers.workspace import WorkspaceCreate, WorkspacePatch, WorkspaceSerializer
from api.views import params
from api.views.common import read_body


@api_view(['GET', 'POST'])
def workspace_list(req: Request):
    if req.method == 'GET':
        return Response(WorkspaceSerializer(workspaces.list_workspaces(), many=True).data)
    workspace = workspaces.create_workspace(**read_body(WorkspaceCreate, req))
    return Response(WorkspaceSerializer(workspace).data, status=201)


@api_view(['PATCH', 'DELETE'])
def workspace_detail(req: Request, workspace_id: int):
    if req.method == 'DELETE':
        workspaces.delete_workspace(workspace_id)
        return Response(status=204)
    workspace = workspaces.update_workspace(workspace_id, read_body(WorkspacePatch, req, partial=True))
    return Response(WorkspaceSerializer(workspace).data)


@api_view(['POST'])
def workspace_move(req: Request, workspace_id: int):
    workspace = workspaces.move_workspace(workspace_id, **read_body(MoveInput, req))
    return Response(WorkspaceSerializer(workspace).data)


@api_view(['GET'])
def workspace_tasks(req: Request, workspace_id: int):
    found = tasks.list_in_workspace(
        workspace_id,
        sort=params.one_of(req, 'sort', tasks.SORT_KEYS, 'position'),
        q=req.query_params.get('q'),
        done_since=params.moment(req, 'done_since'),
    )
    return Response(TaskSerializer(found, many=True).data)
