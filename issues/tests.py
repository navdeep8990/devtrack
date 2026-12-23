"""
Tests for DevTrack's defensive validation.

Each test works on temporary copies of reporters.json / issues.json, so the
real data files are never touched. Run with: python manage.py test issues
"""
import json
import os
import tempfile

from django.test import TestCase

from issues import views

REPORTER = {'id': 1, 'name': 'Navdeep Singh', 'email': 'navdeep@example.com', 'team': 'backend'}
ISSUE = {
    'id': 1, 'title': 'Login button broken', 'description': 'iOS 17 users cannot tap it',
    'status': 'open', 'priority': 'high', 'reporter_id': 1,
}


class DefensiveValidationTests(TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.reporters_file = os.path.join(self.tmp.name, 'reporters.json')
        self.issues_file = os.path.join(self.tmp.name, 'issues.json')
        for path, records in ((self.reporters_file, [REPORTER]), (self.issues_file, [])):
            with open(path, 'w') as f:
                json.dump(records, f)
        self.old_files = (views.REPORTERS_FILE, views.ISSUES_FILE)
        views.REPORTERS_FILE, views.ISSUES_FILE = self.reporters_file, self.issues_file

    def tearDown(self):
        views.REPORTERS_FILE, views.ISSUES_FILE = self.old_files
        self.tmp.cleanup()

    def post(self, url, body):
        raw = body if isinstance(body, (str, bytes)) else json.dumps(body)
        return self.client.post(url, data=raw, content_type='application/json')

    def assertError(self, response, status, text=None):
        self.assertEqual(response.status_code, status, response.content)
        self.assertIn('error', response.json())
        if text:
            self.assertIn(text, response.json()['error'])

    # --- malformed JSON ----------------------------------------------------
    def test_malformed_json(self):
        for url in ('/api/reporters/', '/api/issues/'):
            self.assertError(self.post(url, '{"id": 1, "name": '), 400, 'Malformed JSON')

    def test_empty_body(self):
        self.assertError(self.post('/api/reporters/', ''), 400, 'empty')

    def test_body_not_an_object(self):
        self.assertError(self.post('/api/issues/', '[1, 2, 3]'), 400, 'JSON object')

    def test_invalid_utf8(self):
        self.assertError(self.post('/api/reporters/', b'\xff\xfe'), 400, 'Malformed JSON')

    # --- missing fields / wrong types ---------------------------------------
    def test_missing_reporter_fields(self):
        response = self.post('/api/reporters/', {'id': 2, 'name': 'A'})
        self.assertError(response, 400, 'email, team')

    def test_missing_issue_fields(self):
        response = self.post('/api/issues/', {'id': 2, 'title': 'x'})
        self.assertError(response, 400, 'description, status, priority, reporter_id')

    def test_null_field_counts_as_missing(self):
        self.assertError(self.post('/api/reporters/', {**REPORTER, 'id': 2, 'team': None}), 400, 'team')

    def test_non_string_email(self):
        self.assertError(self.post('/api/reporters/', {**REPORTER, 'id': 2, 'email': 123}), 400, 'email')

    def test_blank_name(self):
        self.assertError(self.post('/api/reporters/', {**REPORTER, 'id': 2, 'name': '   '}), 400, 'Name')

    def test_invalid_status_and_priority(self):
        self.assertError(self.post('/api/issues/', {**ISSUE, 'status': 'done'}), 400, 'status')
        self.assertError(self.post('/api/issues/', {**ISSUE, 'priority': 'urgent'}), 400, 'priority')

    # --- invalid IDs ----------------------------------------------------------
    def test_invalid_ids_in_body(self):
        for bad in ('abc', 1.5, True, -1, 0, [1]):
            self.assertError(self.post('/api/reporters/', {**REPORTER, 'id': bad}), 400, 'id')
            self.assertError(self.post('/api/issues/', {**ISSUE, 'reporter_id': bad}), 400, 'reporter_id')

    def test_invalid_ids_in_query(self):
        for bad in ('abc', '1.5', '-1', '0', ''):
            self.assertError(self.client.get('/api/reporters/', {'id': bad}), 400, 'id')
            self.assertError(self.client.get('/api/issues/', {'id': bad}), 400, 'id')

    def test_unknown_ids_return_404(self):
        self.assertError(self.client.get('/api/reporters/', {'id': 99}), 404, 'not found')
        self.assertError(self.client.get('/api/issues/', {'id': 99}), 404, 'not found')

    def test_invalid_status_filter(self):
        self.assertError(self.client.get('/api/issues/', {'status': 'done'}), 400, 'status')

    # --- duplicate IDs ------------------------------------------------------
    def test_duplicate_reporter_id(self):
        self.assertError(self.post('/api/reporters/', REPORTER), 400, 'already exists')

    def test_duplicate_issue_id(self):
        self.assertEqual(self.post('/api/issues/', ISSUE).status_code, 201)
        self.assertError(self.post('/api/issues/', ISSUE), 400, 'already exists')
        with open(self.issues_file) as f:
            self.assertEqual(len(json.load(f)), 1)

    # --- nonexistent reporter ----------------------------------------------
    def test_issue_with_unknown_reporter(self):
        self.assertError(self.post('/api/issues/', {**ISSUE, 'reporter_id': 42}), 400, 'does not exist')
        with open(self.issues_file) as f:
            self.assertEqual(json.load(f), [])

    # --- missing / corrupted data files ------------------------------------
    def test_missing_data_file_is_empty_list(self):
        os.remove(self.issues_file)
        response = self.client.get('/api/issues/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])

    def test_corrupted_data_file_returns_json_500(self):
        with open(self.issues_file, 'w') as f:
            f.write('{not json')
        self.assertError(self.client.get('/api/issues/'), 500, 'corrupted')

    # --- happy paths still work ---------------------------------------------
    def test_valid_requests(self):
        response = self.post('/api/reporters/', {**REPORTER, 'id': 2, 'email': 'a@b.com'})
        self.assertEqual(response.status_code, 201)
        response = self.post('/api/issues/', {**ISSUE, 'priority': 'critical'})
        self.assertEqual(response.status_code, 201)
        self.assertIn('[URGENT]', response.json()['message'])
        self.assertEqual(self.client.get('/api/issues/', {'id': '1'}).status_code, 200)
        self.assertEqual(len(self.client.get('/api/issues/', {'status': 'open'}).json()), 1)

    def test_method_not_allowed(self):
        self.assertError(self.client.delete('/api/issues/'), 405)
