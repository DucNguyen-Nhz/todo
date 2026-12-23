from api.test.base import ApiTestCase


class WorkspaceTests(ApiTestCase):
    def test_create_and_list(self):
        home = self.workspace(' Home ', icon='home')
        self.assertEqual((home['label'], home['icon'], home['parent_id'], home['position']), ('Home', 'home', None, 0))
        self.assertRegex(home['created_at'], r'^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$')
        self.assertEqual(self.workspace('Work')['position'], 1)
        child = self.workspace('Child', parent_id=home['id'])
        self.assertEqual([w['id'] for w in self.get('/workspaces')][-1], child['id'])

    def test_invalid(self):
        for body in ({}, {'label': ' '}, {'label': 5}, {'label': 'x', 'icon': 'nope'}, {'label': 'x', 'nope': 1}, [1]):
            error = self.post('/workspaces', body, 400)['error']
            self.assertEqual(error['code'], 'invalid_request')
        self.post('/workspaces', {'label': 'x', 'parent_id': 99}, 404)
        self.patch('/workspaces/99', {'label': 'x'}, 404)

    def test_patch(self):
        home = self.workspace(icon='home')
        self.assertEqual(self.patch(f'/workspaces/{home["id"]}', {'label': 'Flat'})['icon'], 'home')
        self.assertIsNone(self.patch(f'/workspaces/{home["id"]}', {'icon': None})['icon'])

    def test_move(self):
        a, b, c = (self.workspace(x) for x in 'abc')
        self.post(f'/workspaces/{c["id"]}/move', {'parent_id': None, 'position': 0})
        self.assertEqual([w['label'] for w in self.get('/workspaces')], ['c', 'a', 'b'])
        moved = self.post(f'/workspaces/{a["id"]}/move', {'parent_id': b['id'], 'position': 9})
        self.assertEqual((moved['parent_id'], moved['position']), (b['id'], 0))
        self.assertEqual([w['position'] for w in self.get('/workspaces')], [0, 1, 0])
        for target in (a, b):
            error = self.post(f'/workspaces/{b["id"]}/move', {'parent_id': target['id'], 'position': 0}, 409)['error']
            self.assertEqual(error['code'], 'conflict')

    def test_delete_cascades_and_keeps_history(self):
        root, other = self.workspace('root'), self.workspace('other')
        child = self.workspace('child', parent_id=root['id'])
        todo = self.todo(child, 'gone')
        self.call('DELETE', f'/workspaces/{root["id"]}', status=204)
        self.assertEqual([(w['id'], w['position']) for w in self.get('/workspaces')], [(other['id'], 0)])
        self.assertEqual(self.get('/todos'), [])
        event = self.get('/events?kind=deleted')['items'][0]
        self.assertEqual((event['todo_id'], event['data']), (todo['id'], {'cascade_from': root['id']}))


class ErrorTests(ApiTestCase):
    def test_every_error_is_json(self):
        self.assertEqual(self.get('/nope', 404)['error']['code'], 'not_found')
        self.assertEqual(self.call('PUT', '/todos', {}, 405)['error']['code'], 'invalid_request')
        response = self.client.generic('POST', '/api/v1/todos', '{bad', 'application/json')
        self.assertEqual((response.status_code, response.json()['error']['code']), (400, 'invalid_request'))

    def test_cors_allows_the_web_dev_server_only(self):
        for origin, allowed in (('http://localhost:5173', True), ('http://evil.example', False)):
            response = self.client.get('/api/v1/workspaces', headers={'origin': origin})
            self.assertEqual('access-control-allow-origin' in response.headers, allowed)
