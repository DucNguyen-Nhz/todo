from django.test import TestCase

API = '/api/v1'


class ApiTestCase(TestCase):
    """JSON helpers; every call checks the status it expects."""

    def call(self, method: str, path: str, body=None, status: int = 200):
        response = self.client.generic(
            method, API + path, '' if body is None else self.client._encode_json(body, 'application/json'), 'application/json'
        )
        self.assertEqual(response.status_code, status, response.content)
        return response.json() if response.content else None

    def get(self, path: str, status: int = 200):
        return self.call('GET', path, status=status)

    def post(self, path: str, body=None, status: int = 200):
        return self.call('POST', path, body, status)

    def patch(self, path: str, body, status: int = 200):
        return self.call('PATCH', path, body, status)

    def workspace(self, label: str = 'Home', **fields) -> dict:
        return self.post('/workspaces', {'label': label, **fields}, 201)

    def todo(self, workspace: dict, label: str = 'x', **fields) -> dict:
        return self.post('/todos', {'workspace_id': workspace['id'], 'label': label, **fields}, 201)

    def labels(self, workspace: dict, query: str = '') -> list[str]:
        return [t['label'] for t in self.get(f'/workspaces/{workspace["id"]}/todos{query}')]
