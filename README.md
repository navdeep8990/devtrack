# DevTrack

A backend API for tracking engineering issues, built with Django. Engineers (Reporters) file bugs (Issues), set priorities and track status, like a stripped-down GitHub Issues.

Data is stored in two JSON files, `reporters.json` and `issues.json`, instead of a database. The data model is written as plain Python classes using OOP in [`issues/models.py`](issues/models.py).

---

## Project structure

```
devtrack/
├── manage.py
├── requirements.txt
├── reporters.json        # stored reporters
├── issues.json           # stored issues
├── devtrack/
│   ├── settings.py       # "issues" app registered in INSTALLED_APPS
│   └── urls.py           # includes issues/urls.py under /api/
└── issues/
    ├── models.py         # OOP classes: BaseEntity, Reporter, Issue, CriticalIssue, LowPriorityIssue
    ├── views.py          # endpoint logic + JSON file read/write
    └── urls.py           # /api/reporters/ and /api/issues/
```

---

## How to run the project

**Requirements:** Python 3.12 and Git.

1. Clone the repository and go into it:
   ```bash
   git clone https://github.com/navdeep8990/devtrack.git
   cd devtrack
   ```
2. Create and activate a virtual environment:
   ```bash
   # Windows (PowerShell)
   py -3.12 -m venv venv
   .\venv\Scripts\Activate.ps1

   # macOS / Linux
   python3.12 -m venv venv
   source venv/bin/activate
   ```
3. Install the dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Start the server **from the project root** (the folder with `manage.py`), because the views open `issues.json` and `reporters.json` from the current folder:
   ```bash
   python manage.py runserver
   ```
5. The API is now available at `http://127.0.0.1:8000/api/`. Test it with Postman. For POST requests, choose **Body → raw → JSON**.

No database migrations are needed for the API, because all data is stored in `reporters.json` and `issues.json`.

---

## Data model

**Reporter**: a person who files issues.

| Field | Description |
|---|---|
| `id` | unique integer |
| `name` | full name (cannot be empty) |
| `email` | contact email (must contain `@`) |
| `team` | e.g. backend, frontend, devops |

**Issue**: a bug report or task filed by a Reporter.

| Field | Description |
|---|---|
| `id` | unique integer |
| `title` | short summary (cannot be empty) |
| `description` | full details |
| `status` | one of `open`, `in_progress`, `resolved`, `closed` |
| `priority` | one of `low`, `medium`, `high`, `critical` |
| `reporter_id` | ID of the Reporter who filed it |
| `created_at` | optional; set automatically with `str(datetime.now())` when the issue is created |

**Relationship:** One Reporter can file many Issues (1:many). The `reporter_id` is stored inside the Issue.

### OOP design

- **`BaseEntity`** (abstract base class) declares an abstract `validate()` method and a shared `to_dict()` method.
- **`Reporter`** and **`Issue`** inherit from `BaseEntity` and implement their own `validate()`.
- **`CriticalIssue`** and **`LowPriorityIssue`** inherit from `Issue` and override `describe()`:

| Priority | Class used | `describe()` message |
|---|---|---|
| `critical` | `CriticalIssue` | `[URGENT] <title> — needs immediate attention` |
| `low` | `LowPriorityIssue` | `<title> — low priority, handle when free` |
| `medium` / `high` | `Issue` | `<title> [<priority>]` |

---

## API endpoints

Base URL: `http://127.0.0.1:8000`

### Reporters

| Method | Endpoint | What it does |
|---|---|---|
| POST | `/api/reporters/` | Creates a new reporter. Validates the data and saves it to `reporters.json`. Returns **201**. |
| GET | `/api/reporters/` | Returns all reporters. |
| GET | `/api/reporters/?id=1` | Returns one reporter by ID, or **404** `{"error": "Reporter not found"}`. |

**Example: POST `/api/reporters/`**
```json
{
    "id": 1,
    "name": "Asha Rao",
    "email": "asha@example.com",
    "team": "backend"
}
```

### Issues

| Method | Endpoint | What it does |
|---|---|---|
| POST | `/api/issues/` | Creates a new issue. Picks `CriticalIssue`, `LowPriorityIssue` or `Issue` based on priority, validates it, saves it to `issues.json` and returns it with a `message` from `describe()`. Returns **201**. |
| GET | `/api/issues/` | Returns all issues. |
| GET | `/api/issues/?id=1` | Returns one issue by ID, or **404** `{"error": "Issue not found"}`. |
| GET | `/api/issues/?status=open` | Returns all issues with the given status. |

**Example: POST `/api/issues/`**

Request:
```json
{
    "id": 1,
    "title": "Login button not working on mobile",
    "description": "Users on iOS 17 cannot tap the login button",
    "status": "open",
    "priority": "critical",
    "reporter_id": 1
}
```

Response: **201 Created**
```json
{
    "id": 1,
    "title": "Login button not working on mobile",
    "description": "Users on iOS 17 cannot tap the login button",
    "status": "open",
    "priority": "critical",
    "reporter_id": 1,
    "created_at": "2026-12-05 01:30:00.123456",
    "message": "[URGENT] Login button not working on mobile — needs immediate attention"
}
```

### Error responses

| Status | When | Example body |
|---|---|---|
Every error is returned as JSON in the form `{"error": "..."}`. Bad input never causes a server error.

| Status | When | Example body |
|---|---|---|
| **400** Bad Request | Malformed JSON, an empty body, or a body that isn't a JSON object | `{"error": "Malformed JSON in request body."}` |
| **400** Bad Request | A required field is missing or `null` (all missing fields are listed) | `{"error": "Missing required field(s): email, team"}` |
| **400** Bad Request | A text field (`name`, `email`, `team`, `title`, `description`, `status`, `priority`) is not a string | `{"error": "'email' must be a string."}` |
| **400** Bad Request | `id` or `reporter_id` (in the body or in `?id=`) is not a positive integer, e.g. `"abc"`, `1.5`, `true`, `0`, `-1` | `{"error": "'id' must be a positive integer."}` |
| **400** Bad Request | A reporter or issue with that `id` already exists | `{"error": "Issue with id 1 already exists."}` |
| **400** Bad Request | The issue's `reporter_id` doesn't match any reporter | `{"error": "Reporter with id 42 does not exist."}` |
| **400** Bad Request | `validate()` fails: empty or blank title or name, invalid email, or a status or priority that isn't allowed (this includes `?status=` filters) | `{"error": "Title cannot be empty"}` |
| **404** Not Found | No record with the given `?id=` | `{"error": "Issue not found"}` |
| **405** Method Not Allowed | Any method other than GET or POST | `{"error": "Method not allowed"}` |
| **500** Internal Server Error | `reporters.json` or `issues.json` on disk is not valid JSON. A missing or empty file is treated as an empty list. | `{"error": "Data file issues.json is corrupted."}` |

Nothing is written to disk unless every check passes.

How it works: the helpers in [`issues/views.py`](issues/views.py) (`parse_json_body`, `require_fields`, `require_strings`, `parse_id`, `load_records`) raise an `APIError`. The `@handle_api_errors` decorator on each endpoint turns that into the JSON response above.

The tests in [`issues/tests.py`](issues/tests.py) cover every case and run on temporary copies of the data files:

```bash
python manage.py test issues
```

---

## Postman screenshots

### Success: POST `/api/issues/` (201 Created)
![POST issue success](screenshots/post_issue_success.png)

### Failure: POST `/api/issues/` with an empty title (400 Bad Request)
![POST issue validation failure](screenshots/post_issue_failure.png)

### Failure: GET `/api/issues/?id=99` (404 Not Found)
![GET issue not found](screenshots/get_issue_not_found.png)

---

## Design decision

**Validation lives in the model classes, not in the views.**

Each class's `validate()` method raises a `ValueError` with a readable message, like `'Title cannot be empty'`. The view catches it and returns it as a **400** response. This keeps all the data rules in one place (`issues/models.py`), so the views only deal with HTTP: reading the request, saving to the JSON file and sending the response. Adding a new rule only means changing the model class.

The same idea applies to the priority subclasses. The view only chooses which class to create, and each class knows how to `describe()` itself. That's method overriding instead of a long `if/else` that builds the message in the view.

**Other decisions:**
- **Each URL has one view that switches on the HTTP method.** `/api/issues/` handles both GET and POST, so the URL structure matches the assignment exactly. POST views are marked `@csrf_exempt` so Postman can call them without a CSRF token.
