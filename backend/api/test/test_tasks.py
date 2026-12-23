from datetime import UTC, date, datetime
from unittest import mock

from django.test import SimpleTestCase

from api.domain.recurrence import next_due
from api.test.base import ApiTestCase
from core.errors import Invalid

NOW = datetime(2026, 12, 13, 20, 0, tzinfo=UTC)  # already the 14th in Ho Chi Minh City


def at(moment: datetime):
    return mock.patch('django.utils.timezone.now', return_value=moment)


class TaskTests(ApiTestCase):
    def setUp(self):
        self.home = self.workspace()

    def test_defaults(self):
        todo = self.todo(self.home, 'Pay')
        expected = {
            'label': 'Pay', 'done': False, 'due': None, 'urgency': 1, 'important': False, 'effort': None,
            'recurrence': None, 'notes': '', 'completed_at': None, 'position': 0, 'parent_id': None,
        }  # fmt: skip
        self.assertEqual({k: todo[k] for k in expected}, expected)

    def test_invalid_fields(self):
        bad = {
            'label': ['', None, 1, 'x' * 501], 'due': ['soon', '2026-02-30', '20261213', 5], 'urgency': [0, 5, '2', True],
            'important': ['yes', 1], 'effort': [-1, 1.5, '5', 2**40], 'recurrence': ['0d', 'weekly', '1d\n', 5],
            'notes': [5], 'parent_id': ['1', 99], 'unknown': [1],
        }  # fmt: skip
        for field, values in bad.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    self.post('/todos', {'workspace_id': self.home['id'], 'label': 'x', field: value}, 400)
        self.post('/todos', {'label': 'x'}, 400)
        self.post('/todos', {'workspace_id': 99, 'label': 'x'}, 404)

    def test_patch_logs_changes_and_null_clears(self):
        todo = self.todo(self.home, due='2026-12-20', urgency=3, notes='n')
        after = self.patch(f'/todos/{todo["id"]}', {'due': None, 'urgency': None, 'notes': None, 'label': 'x'})
        self.assertEqual((after['due'], after['urgency'], after['notes']), (None, 1, ''))
        event = self.get('/events?kind=updated')['items'][0]
        changes = {'due': ['2026-12-20', None], 'urgency': [3, 1], 'notes': ['n', '']}
        self.assertEqual(event['data'], {'changes': changes})
        self.patch(f'/todos/{todo["id"]}', {'done': None}, 400)

    def test_toggle_twice(self):
        path = f'/todos/{self.todo(self.home)["id"]}/toggle'
        done = self.post(path)
        self.assertTrue(done['done'] and done['completed_at'])
        again = self.post(path)
        self.assertEqual((again['done'], again['completed_at']), (False, None))
        reopened, completed = self.get('/events?kind=completed,reopened')['items']
        self.assertEqual(reopened['data'], {'event_id': completed['id']})

    def test_time_zone_decides_today(self):
        with at(NOW):
            for tz, due, on_time in (('UTC', '2026-12-14', True), ('Asia/Ho_Chi_Minh', '2026-12-15', False), ('%2B07:00', '2026-12-15', False)):
                todo = self.todo(self.home, recurrence='1d', due='2026-12-13')
                self.assertEqual(self.post(f'/todos/{todo["id"]}/toggle?tz={tz}')['due'], due)
                self.assertEqual(self.get('/events?kind=completed')['items'][0]['data']['on_time'], on_time)
        self.post(f'/todos/{todo["id"]}/toggle?tz=Mars', status=400)

    def test_move(self):
        a, b, c = (self.todo(self.home, x) for x in 'abc')
        self.post(f'/todos/{a["id"]}/move', {'parent_id': None, 'position': 1})
        self.assertEqual(self.labels(self.home), ['b', 'a', 'c'])
        self.post(f'/todos/{c["id"]}/move', {'parent_id': b['id'], 'position': 0})
        self.assertEqual(self.labels(self.home), ['b', 'c', 'a'])
        data = self.get('/events?kind=moved')['items'][0]['data']
        self.assertEqual(data, {'from': {'parent_id': None, 'position': 2}, 'to': {'parent_id': b['id'], 'position': 0}})
        other = self.todo(self.workspace('other'))
        for parent in (b, c, other):
            self.post(f'/todos/{b["id"]}/move', {'parent_id': parent['id'], 'position': 0}, 409)
        self.post(f'/todos/{b["id"]}/move', {'parent_id': None}, 400)

    def test_delete_takes_subtasks(self):
        root = self.todo(self.home, 'root')
        self.todo(self.home, 'sub', parent_id=root['id'])
        last = self.todo(self.home, 'last')
        self.call('DELETE', f'/todos/{root["id"]}', status=204)
        self.assertEqual([(t['id'], t['position']) for t in self.get('/todos')], [(last['id'], 0)])
        self.assertEqual(len(self.get('/events?kind=deleted')['items']), 2)

    def test_sorting(self):
        self.todo(self.home, 'b', due='2026-12-20', urgency=1)
        self.todo(self.home, 'A', urgency=4)
        self.todo(self.home, 'c', due='2026-12-10', urgency=2)
        expected = {'position': 'bAc', 'due': 'cbA', 'urgency': 'Acb', 'label': 'Abc', 'created': 'bAc'}
        for sort, order in expected.items():
            self.assertEqual(''.join(self.labels(self.home, f'?sort={sort}')), order)
        self.assertEqual(''.join(t['label'] for t in self.get('/todos')), 'cbA')
        self.get(f'/workspaces/{self.home["id"]}/todos?sort=nope', 400)

    def test_search_keeps_ancestors(self):
        root = self.todo(self.home, 'Trip')
        self.todo(self.home, 'Book FLIGHTS', parent_id=root['id'])
        self.todo(self.home, 'Other')
        self.assertEqual(self.labels(self.home, '?q=flight'), ['Trip', 'Book FLIGHTS'])

    def test_done_since_hides_whole_finished_trees(self):
        with at(datetime(2026, 12, 12, 10, tzinfo=UTC)):
            for label, sub_done in (('finished', True), ('half', False)):
                root = self.todo(self.home, label)
                sub = self.todo(self.home, f'{label} sub', parent_id=root['id'])
                self.post(f'/todos/{root["id"]}/toggle')
                if sub_done:
                    self.post(f'/todos/{sub["id"]}/toggle')
        self.assertEqual(self.labels(self.home, '?done_since=2026-12-13T00:00:00%2B07:00'), ['half', 'half sub'])
        self.assertEqual(len(self.labels(self.home, '?done_since=2026-12-12T00:00:00Z')), 4)
        self.get(f'/workspaces/{self.home["id"]}/todos?done_since=2026-12-13T00:00:00', 400)

    def test_failed_change_leaves_no_event(self):
        todo = self.todo(self.home, recurrence='9999y')
        self.post(f'/todos/{todo["id"]}/toggle', status=400)
        self.assertEqual(self.get('/events?kind=completed')['items'], [])


class ReopenTests(ApiTestCase):
    def test_recurring_gets_its_due_back_once(self):
        todo = self.todo(self.workspace(), recurrence='1w', due='2026-12-13')
        self.post(f'/todos/{todo["id"]}/toggle')
        event = self.get('/events?kind=completed')['items'][0]
        self.assertEqual(self.post(f'/events/{event["id"]}/reopen')['due'], '2026-12-13')
        self.post(f'/events/{event["id"]}/reopen', status=409)
        self.assertEqual(self.get('/events?kind=completed&exclude_reopened=true')['items'], [])

    def test_not_found_and_wrong_kind(self):
        todo = self.todo(self.workspace())
        created = self.get('/events')['items'][0]
        self.post(f'/events/{created["id"]}/reopen', status=409)
        self.post('/events/999/reopen', status=404)
        self.post(f'/todos/{todo["id"]}/toggle')
        completed = self.get('/events?kind=completed')['items'][0]
        self.call('DELETE', f'/todos/{todo["id"]}', status=204)
        self.post(f'/events/{completed["id"]}/reopen', status=404)


class NextDueTests(SimpleTestCase):
    def test_intervals(self):
        today = date(2026, 12, 13)
        for due, recurrence, expected in (
            ('2026-12-13', '1d', '2026-12-14'),
            ('2026-12-01', '5d', '2026-12-16'),
            ('2026-12-20', '1w', '2026-12-27'),  # done early: still one interval on
            ('2026-11-29', '2w', '2026-12-27'),
            ('2026-11-30', '1m', '2026-12-30'),
            ('2027-01-31', '1m', '2027-02-28'),
            ('2024-02-29', '1y', '2027-02-28'),
        ):
            with self.subTest(due=due, recurrence=recurrence):
                self.assertEqual(next_due(date.fromisoformat(due), recurrence, today).isoformat(), expected)
        for recurrence in ('999999999d', '99999y'):
            with self.assertRaises(Invalid):
                next_due(today, recurrence, today)
