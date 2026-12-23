from django.urls import path, re_path

from api.views import common, events, reports, tasks, workspace

urlpatterns = [
    path('workspaces', workspace.workspace_list),
    path('workspaces/<int:workspace_id>', workspace.workspace_detail),
    path('workspaces/<int:workspace_id>/move', workspace.workspace_move),
    path('workspaces/<int:workspace_id>/todos', workspace.workspace_tasks),
    path('todos', tasks.task_list),
    path('todos/<int:task_id>', tasks.task_detail),
    path('todos/<int:task_id>/toggle', tasks.task_toggle),
    path('todos/<int:task_id>/move', tasks.task_move),
    path('events', events.event_list),
    path('events/<int:event_id>/reopen', events.event_reopen),
    path('reports/summary', reports.summary),
    path('reports/timeseries', reports.timeseries),
    path('reports/workspaces', reports.per_workspace),
    path('reports/overdue', reports.overdue),
    path('reports/recurring', reports.recurring),
    re_path('', common.no_route),  # unknown paths get the API's JSON error
]
