"""SQLAlchemy ORM models.

Import every model module here so Alembic autogenerate and ``Base.metadata``
see the full schema.
"""

from app.models.approvals import Approval, ApprovalEvent
from app.models.automations import Automation, AutomationRun, SchedulerLease
from app.models.audit_log import AuditLog
from app.models.base import Base
from app.models.calendar import CalendarEvent, CalendarEventChange
from app.models.communications import EmailDraft, EmailDraftVersion
from app.models.documents import Document, DocumentVersion
from app.models.ai import AIActionLog, AIProposal, AISettings
from app.models.presentations import Presentation, Slide
from app.models.research import ResearchReport, ResearchRun, ResearchSource
from app.models.trackers import Tracker, TrackerColumn, TrackerRow
from app.models.meetings import Meeting, MeetingActionItem, meeting_stakeholders
from app.models.notifications import Notification, NotificationPreference
from app.models.password_reset import PasswordResetToken
from app.models.rbac import Permission, Role, role_permissions
from app.models.stakeholders import Project, Stakeholder, StakeholderCommunication, StakeholderNote, StakeholderRequest
from app.models.task import Task, TaskComment, TaskHistory, TaskSubtask
from app.models.user import User
from app.models.user_session import UserSession
from app.models.user_settings import UserSettings

__all__ = [
    "Approval",
    "Automation",
    "AutomationRun",
    "SchedulerLease",
    "ApprovalEvent",
    "AuditLog",
    "Base",
    "CalendarEvent",
    "CalendarEventChange",
    "Document",
    "DocumentVersion",
    "EmailDraft",
    "EmailDraftVersion",
    "Meeting",
    "Notification",
    "NotificationPreference",
    "MeetingActionItem",
    "PasswordResetToken",
    "Project",
    "Stakeholder",
    "StakeholderCommunication",
    "StakeholderNote",
    "StakeholderRequest",
    "Permission",
    "Role",
    "Task",
    "TaskComment",
    "TaskHistory",
    "AIActionLog",
    "AIProposal",
    "AISettings",
    "Presentation",
    "ResearchReport",
    "ResearchRun",
    "ResearchSource",
    "Slide",
    "TaskSubtask",
    "Tracker",
    "TrackerColumn",
    "TrackerRow",
    "User",
    "UserSession",
    "UserSettings",
    "meeting_stakeholders",
    "role_permissions",
]
