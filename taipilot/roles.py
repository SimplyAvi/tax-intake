"""Who may do what. Four roles, one per account.

admin     runs the office: accounts, roles, client assignment, settings. Sees no client content (no documents, fields, images or hand-off sheets).
preparer  reads, corrects and hands off the documents of assigned clients.
reviewer  does what a preparer does for assigned clients and is the only role that approves or reopens a document, so no one approves their own work alone.
auditor   reads the audit log and the chain check. Sees no client content and the log withholds field values.
"""
from __future__ import annotations

ADMIN, PREPARER, REVIEWER, AUDITOR = "admin", "preparer", "reviewer", "auditor"
ROLES = (ADMIN, PREPARER, REVIEWER, AUDITOR)
LABELS = {ADMIN: "office administrator", PREPARER: "preparer", REVIEWER: "reviewer", AUDITOR: "auditor"}
BLURBS = {
    ADMIN: "Adds people, assigns clients, changes settings. Cannot open client documents.",
    PREPARER: "Works on the clients assigned to them: reads, corrects and hands off documents.",
    REVIEWER: "Everything a preparer does on assigned clients, and the only role that approves a document.",
    AUDITOR: "Reads the audit log. Cannot open client documents or change anything.",
}
STAFF = {PREPARER, REVIEWER}  # roles that open client content, and only for assigned clients
CAN_APPROVE = {REVIEWER}
CAN_READ_LOG = {ADMIN, AUDITOR}
CAN_ADMIN = {ADMIN}
