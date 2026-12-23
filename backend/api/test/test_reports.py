from datetime import UTC, datetime

from api.test.base import ApiTestCase
from api.test.test_tasks import at


def day(n: int, hour: int = 12) -> datetime:
    return datetime(2026, 12, n, hour, tzinfo=UTC)


class ReportTests(ApiTestCase):
    """Today is Sunday 13 December 2026."""

    def setUp(self):
        self.home = self.workspace('Home')
        self.child = self.workspace('Child', parent_id=self.home['id'])
        for n, due, effort in ((10, '2026-12-10', 30), (12, '2026-12-11', 60), (13, None, None)):
            with at(day(n)):
                todo = self.todo(self.child, f'done {n}', due=due, effort=effort)
                self.post(f'/todos/{todo["id"]}/toggle')
        with at(day(13)):
            self.late = self.todo(self.home, 'late', due='2026-12-03', effort=15)
        clock = at(day(13, 13))
        clock.start()
        self.addCleanup(clock.stop)

    def test_summary(self):
        expected = {
            'from': '2026-11-14', 'to': '2026-12-13', 'tz': 'UTC', 'created': 4, 'completed': 3, 'reopened': 0,
            'deleted': 0, 'completed_on_time': 2, 'effort_completed_minutes': 90, 'open_now': 1, 'overdue_now': 1,
            'effort_open_minutes': 15, 'current_streak_days': 2,
        }  # fmt: skip
        self.assertEqual(self.get('/reports/summary'), expected)
        scoped = self.get(f'/reports/summary?workspace_id={self.home["id"]}&include_children=false')
        self.assertEqual((scoped['completed'], scoped['open_now']), (0, 1))

    def test_streak_survives_until_tonight(self):
        with at(day(14)):
            self.assertEqual(self.get('/reports/summary')['current_streak_days'], 2)
        with at(day(15)):
            self.assertEqual(self.get('/reports/summary')['current_streak_days'], 0)

    def test_cancelled_completion_does_not_count(self):
        newest = self.get('/events?kind=completed')['items'][0]
        self.post(f'/events/{newest["id"]}/reopen')
        summary = self.get('/reports/summary')
        self.assertEqual((summary['completed'], summary['reopened'], summary['current_streak_days']), (2, 1, 1))

    def test_timeseries(self):
        points = self.get('/reports/timeseries?from=2026-12-10&to=2026-12-13')['points']
        self.assertEqual([p['completed'] for p in points], [1, 0, 1, 1])
        self.assertEqual(points[2], {'start': '2026-12-12', 'created': 1, 'completed': 1, 'effort_completed_minutes': 60})
        weeks = self.get('/reports/timeseries?from=2026-12-01&bucket=week')['points']
        self.assertEqual([(p['start'], p['completed']) for p in weeks], [('2026-11-30', 0), ('2026-12-07', 3)])
        months = self.get('/reports/timeseries?from=2026-11-20&bucket=month')['points']
        self.assertEqual([(p['start'], p['completed']) for p in months], [('2026-11-01', 0), ('2026-12-01', 3)])

    def test_time_zone_moves_days(self):
        # 12:00 UTC is already the next day at +13:00.
        points = self.get('/reports/timeseries?from=2026-12-10&to=2026-12-13&tz=%2B13:00')['points']
        self.assertEqual([p['completed'] for p in points], [0, 1, 0, 1])

    def test_workspaces_and_overdue(self):
        rows = self.get('/reports/workspaces')
        self.assertEqual([(r['label'], r['open_now'], r['overdue_now'], r['completed']) for r in rows], [('Home', 1, 1, 0), ('Child', 0, 0, 3)])
        row = self.get('/reports/overdue')[0]
        self.assertEqual((row['todo']['id'], row['days_overdue']), (self.late['id'], 10))

    def test_recurring(self):
        todo = self.todo(self.home, 'water', recurrence='1d', due='2026-12-13')
        for _ in range(2):
            self.post(f'/todos/{todo["id"]}/toggle')
        row = self.get('/reports/recurring')[0]
        self.assertEqual((row['completions'], row['on_time'], row['current_streak']), (2, 2, 2))
        self.assertEqual(row['last_completed_at'], '2026-12-13T13:00:00Z')

    def test_event_pages(self):
        ids, cursor = [], ''
        while cursor is not None:
            page = self.get(f'/events?limit=3&cursor={cursor}')
            ids += [e['id'] for e in page['items']]
            cursor = page['next_cursor']
        self.assertEqual(len(ids), 7)
        self.assertEqual(len(set(ids)), 7)

    def test_invalid(self):
        for query in ('from=x', 'from=2026-12-14&to=2026-12-13', 'tz=Mars', 'tz=%2B99:00', 'bucket=year', 'workspace_id=x', 'to=9999-12-31', 'include_children=1'):
            self.get(f'/reports/timeseries?{query}', 400)
        self.get('/reports/summary?workspace_id=99', 404)
        for query in ('kind=nope', 'limit=0', 'limit=501', 'cursor=999', 'todo_id=x'):
            self.get(f'/events?{query}', 400)
