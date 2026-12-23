import json

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

from issues.models import (
    ALLOWED_STATUSES,
    CriticalIssue,
    Issue,
    LowPriorityIssue,
    Reporter,
)

# Data is stored in these two JSON files (in the project root, next to manage.py).
# Run the server from the project root: python manage.py runserver
REPORTERS_FILE = 'reporters.json'
ISSUES_FILE = 'issues.json'

REPORTER_FIELDS = ['id', 'name', 'email', 'team']
ISSUE_FIELDS = ['id', 'title', 'description', 'status', 'priority', 'reporter_id']


# ---------------------------------------------------------------------------
# Helpers: defensive parsing and validation
# ---------------------------------------------------------------------------
class APIError(Exception):
    """Raised by the helpers below; turned into a JSON error response."""

    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


def error_response(message, status=400):
    return JsonResponse({'error': message}, status=status)


def parse_json_body(request):
    """Return the request body as a dict, or raise APIError(400)."""
    if not request.body:
        raise APIError('Request body is empty. Send a JSON object.')
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise APIError('Malformed JSON in request body.')
    if not isinstance(data, dict):
        raise APIError('Request body must be a JSON object.')
    return data


def require_fields(data, fields):
    """Raise APIError(400) listing every required field that is missing or null."""
    missing = [field for field in fields if data.get(field) is None]
    if missing:
        raise APIError(f"Missing required field(s): {', '.join(missing)}")


def require_strings(data, fields):
    """Raise APIError(400) if any of the given fields is not a string."""
    for field in fields:
        if not isinstance(data[field], str):
            raise APIError(f"'{field}' must be a string.")
        data[field] = data[field].strip()


def parse_id(value, field='id'):
    """
    Turn an ID from the body (int) or the query string (str) into a positive int.
    Raises APIError(400) for anything else, e.g. "abc", 1.5, true, -3.
    """
    if isinstance(value, bool):  # bool is a subclass of int; reject it explicitly
        raise APIError(f"'{field}' must be a positive integer.")
    if isinstance(value, int):
        number = value
    elif isinstance(value, str) and value.strip().isdigit():
        number = int(value.strip())
    else:
        raise APIError(f"'{field}' must be a positive integer.")
    if number < 1:
        raise APIError(f"'{field}' must be a positive integer.")
    return number


def load_records(path):
    """Read a JSON list from disk. A missing or empty file counts as no records."""
    try:
        with open(path, 'r') as f:
            content = f.read().strip()
    except FileNotFoundError:
        return []
    if not content:
        return []
    try:
        records = json.loads(content)
    except json.JSONDecodeError:
        raise APIError(f'Data file {path} is corrupted.', status=500)
    if not isinstance(records, list):
        raise APIError(f'Data file {path} is corrupted.', status=500)
    return records


def save_records(path, records):
    with open(path, 'w') as f:
        json.dump(records, f, indent=4)


def find_by_id(records, record_id):
    for record in records:
        if record.get('id') == record_id:
            return record
    return None


def handle_api_errors(view):
    """Turn APIError into a JSON response so no request ends in an HTML 500 page."""
    def wrapper(request, *args, **kwargs):
        try:
            return view(request, *args, **kwargs)
        except APIError as e:
            return error_response(e.message, e.status)
    wrapper.__name__ = view.__name__
    wrapper.__doc__ = view.__doc__
    return wrapper


# ---------------------------------------------------------------------------
# /api/reporters/
# ---------------------------------------------------------------------------
@csrf_exempt
@handle_api_errors
def reporters(request):
    if request.method == 'POST':
        return create_reporter(request)
    if request.method == 'GET':
        if 'id' in request.GET:
            return get_reporter(request)
        return get_all_reporters(request)
    return error_response('Method not allowed', status=405)


def create_reporter(request):
    data = parse_json_body(request)
    require_fields(data, REPORTER_FIELDS)
    reporter_id = parse_id(data['id'])
    require_strings(data, ['name', 'email', 'team'])

    reporter = Reporter(reporter_id, data['name'], data['email'], data['team'])
    try:
        reporter.validate()
    except ValueError as e:
        return error_response(str(e), status=400)

    reporters = load_records(REPORTERS_FILE)
    if find_by_id(reporters, reporter_id):
        return error_response(f'Reporter with id {reporter_id} already exists.', status=400)

    reporters.append(reporter.to_dict())
    save_records(REPORTERS_FILE, reporters)
    return JsonResponse(reporter.to_dict(), status=201)


def get_all_reporters(request):
    return JsonResponse(load_records(REPORTERS_FILE), safe=False, status=200)


def get_reporter(request):
    reporter_id = parse_id(request.GET.get('id'))
    reporter = find_by_id(load_records(REPORTERS_FILE), reporter_id)
    if reporter is None:
        return error_response('Reporter not found', status=404)
    return JsonResponse(reporter, status=200)


# ---------------------------------------------------------------------------
# /api/issues/
# ---------------------------------------------------------------------------
@csrf_exempt
@handle_api_errors
def issues(request):
    if request.method == 'POST':
        return create_issue(request)
    if request.method == 'GET':
        if 'id' in request.GET:
            return get_issue(request)
        if 'status' in request.GET:
            return get_issues_by_status(request)
        return get_all_issues(request)
    return error_response('Method not allowed', status=405)


def create_issue(request):
    data = parse_json_body(request)
    require_fields(data, ISSUE_FIELDS)
    issue_id = parse_id(data['id'])
    reporter_id = parse_id(data['reporter_id'], 'reporter_id')
    require_strings(data, ['title', 'description', 'status', 'priority'])

    args = (issue_id, data['title'], data['description'],
            data['status'], data['priority'], reporter_id)
    if data['priority'] == 'critical':
        issue = CriticalIssue(*args)
    elif data['priority'] == 'low':
        issue = LowPriorityIssue(*args)
    else:
        issue = Issue(*args)
    try:
        issue.validate()
    except ValueError as e:
        return error_response(str(e), status=400)

    if find_by_id(load_records(REPORTERS_FILE), reporter_id) is None:
        return error_response(f'Reporter with id {reporter_id} does not exist.', status=400)

    issues = load_records(ISSUES_FILE)
    if find_by_id(issues, issue_id):
        return error_response(f'Issue with id {issue_id} already exists.', status=400)

    issues.append(issue.to_dict())
    save_records(ISSUES_FILE, issues)

    response_data = issue.to_dict()
    response_data['message'] = issue.describe()
    return JsonResponse(response_data, status=201)


def get_all_issues(request):
    return JsonResponse(load_records(ISSUES_FILE), safe=False, status=200)


def get_issue(request):
    issue_id = parse_id(request.GET.get('id'))
    issue = find_by_id(load_records(ISSUES_FILE), issue_id)
    if issue is None:
        return error_response('Issue not found', status=404)
    return JsonResponse(issue, status=200)


def get_issues_by_status(request):
    status = request.GET.get('status', '').strip()
    if status not in ALLOWED_STATUSES:
        return error_response(
            f"Invalid status. Allowed values: {', '.join(ALLOWED_STATUSES)}", status=400
        )
    issues = load_records(ISSUES_FILE)
    filtered = [issue for issue in issues if issue.get('status') == status]
    return JsonResponse(filtered, safe=False, status=200)
