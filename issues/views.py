import json

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

from issues.models import Reporter, Issue, CriticalIssue, LowPriorityIssue

# Data is stored in these two JSON files (in the project root, next to manage.py).
# Run the server from the project root: python manage.py runserver
REPORTERS_FILE = 'reporters.json'
ISSUES_FILE = 'issues.json'


# ---------------------------------------------------------------------------
# /api/reporters/
# ---------------------------------------------------------------------------
@csrf_exempt
def reporters(request):
    if request.method == 'POST':
        return create_reporter(request)
    if request.method == 'GET':
        if request.GET.get('id'):
            return get_reporter(request)
        return get_all_reporters(request)
    return JsonResponse({'error': 'Method not allowed'}, status=405)


def create_reporter(request):
    data = json.loads(request.body)

    reporter = Reporter(data['id'], data['name'], data['email'], data['team'])
    try:
        reporter.validate()
    except ValueError as e:
        return JsonResponse({'error': str(e)}, status=400)

    with open(REPORTERS_FILE, 'r') as f:
        reporters = json.load(f)
    reporters.append(reporter.to_dict())
    with open(REPORTERS_FILE, 'w') as f:
        json.dump(reporters, f, indent=4)

    response_data = reporter.to_dict()
    return JsonResponse(response_data, status=201)


def get_all_reporters(request):
    with open(REPORTERS_FILE, 'r') as f:
        reporters = json.load(f)
    return JsonResponse(reporters, safe=False, status=200)


def get_reporter(request):
    reporter_id = int(request.GET.get('id'))
    with open(REPORTERS_FILE, 'r') as f:
        reporters = json.load(f)
    for reporter in reporters:
        if reporter['id'] == reporter_id:
            return JsonResponse(reporter, status=200)
    return JsonResponse({'error': 'Reporter not found'}, status=404)


# ---------------------------------------------------------------------------
# /api/issues/
# ---------------------------------------------------------------------------
@csrf_exempt
def issues(request):
    if request.method == 'POST':
        return create_issue(request)
    if request.method == 'GET':
        if request.GET.get('id'):
            return get_issue(request)
        if request.GET.get('status'):
            return get_issues_by_status(request)
        return get_all_issues(request)
    return JsonResponse({'error': 'Method not allowed'}, status=405)


def create_issue(request):
    data = json.loads(request.body)

    if data['priority'] == 'critical':
        issue = CriticalIssue(data['id'], data['title'], data['description'],
                              data['status'], data['priority'], data['reporter_id'])
    elif data['priority'] == 'low':
        issue = LowPriorityIssue(data['id'], data['title'], data['description'],
                                 data['status'], data['priority'], data['reporter_id'])
    else:
        issue = Issue(data['id'], data['title'], data['description'],
                      data['status'], data['priority'], data['reporter_id'])
    try:
        issue.validate()
    except ValueError as e:
        return JsonResponse({'error': str(e)}, status=400)

    with open(ISSUES_FILE, 'r') as f:
        issues = json.load(f)
    issues.append(issue.to_dict())
    with open(ISSUES_FILE, 'w') as f:
        json.dump(issues, f, indent=4)

    response_data = issue.to_dict()
    response_data['message'] = issue.describe()
    return JsonResponse(response_data, status=201)


def get_all_issues(request):
    with open(ISSUES_FILE, 'r') as f:
        issues = json.load(f)
    return JsonResponse(issues, safe=False, status=200)


def get_issue(request):
    issue_id = int(request.GET.get('id'))
    with open('issues.json', 'r') as f:
        issues = json.load(f)
    for issue in issues:
        if issue['id'] == issue_id:
            return JsonResponse(issue, status=200)
    return JsonResponse({'error': 'Issue not found'}, status=404)


def get_issues_by_status(request):
    status = request.GET.get('status')
    with open(ISSUES_FILE, 'r') as f:
        issues = json.load(f)
    filtered = [issue for issue in issues if issue['status'] == status]
    return JsonResponse(filtered, safe=False, status=200)
