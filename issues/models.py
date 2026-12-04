"""
OOP models for DevTrack.

These are plain Python classes (not Django ORM models). Data is stored in
reporters.json and issues.json, and these classes validate it and turn it
into dictionaries for the JSON responses.
"""
from abc import ABC, abstractmethod
from datetime import datetime

ALLOWED_STATUSES = ["open", "in_progress", "resolved", "closed"]
ALLOWED_PRIORITIES = ["low", "medium", "high", "critical"]


# ---------------------------------------------------------------------------
# Part A - BaseEntity, validate() and to_dict()
# ---------------------------------------------------------------------------
class BaseEntity(ABC):
    @abstractmethod
    def validate(self):
        pass

    def to_dict(self):
        return {
            key: value
            for key, value in self.__dict__.items()
        }


class Reporter(BaseEntity):
    def __init__(self, id, name, email, team):
        self.id = id
        self.name = name
        self.email = email
        self.team = team

    def validate(self):
        if not self.name:
            raise ValueError('Name cannot be empty')
        if '@' not in self.email:
            raise ValueError('Invalid email')


class Issue(BaseEntity):
    def __init__(self, id, title, description, status, priority, reporter_id, created_at=None):
        self.id = id
        self.title = title
        self.description = description
        self.status = status
        self.priority = priority
        self.reporter_id = reporter_id
        # Optional field: set automatically when the issue is created.
        self.created_at = created_at if created_at else str(datetime.now())

    def validate(self):
        if not self.title:
            raise ValueError('Title cannot be empty')
        if self.status not in ALLOWED_STATUSES:
            raise ValueError(
                f"Invalid status. Allowed values: {', '.join(ALLOWED_STATUSES)}"
            )
        if self.priority not in ALLOWED_PRIORITIES:
            raise ValueError(
                f"Invalid priority. Allowed values: {', '.join(ALLOWED_PRIORITIES)}"
            )

    def describe(self):
        return f"{self.title} [{self.priority}]"


# ---------------------------------------------------------------------------
# Part B - Priority subclasses (method overriding)
# ---------------------------------------------------------------------------
class CriticalIssue(Issue):
    def describe(self):
        return f"[URGENT] {self.title} — needs immediate attention"


class LowPriorityIssue(Issue):
    def describe(self):
        return f"{self.title} — low priority, handle when free"
