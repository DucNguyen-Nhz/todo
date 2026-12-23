from rest_framework.decorators import api_view
from rest_framework.request import Request

from core.errors import NotFound


def read_body(serializer_class, req: Request, partial: bool = False) -> dict:
    serializer = serializer_class(data=req.data, partial=partial)
    serializer.is_valid(raise_exception=True)
    return dict(serializer.validated_data)


@api_view(['GET', 'POST', 'PUT', 'PATCH', 'DELETE'])
def no_route(req: Request):
    raise NotFound(f'no route for {req.path}')
