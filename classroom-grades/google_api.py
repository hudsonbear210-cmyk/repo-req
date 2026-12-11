"""Thin wrappers around the Google Classroom, Docs and Drive APIs.

Sign-in happens once in a browser; the token is cached in token.json.
"""

from __future__ import annotations

from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

HERE = Path(__file__).parent
CREDENTIALS_FILE = HERE / "credentials.json"
TOKEN_FILE = HERE / "token.json"

SCOPES = [
    "https://www.googleapis.com/auth/classroom.courses.readonly",
    # Read your own coursework and grades, and turn in your own work.
    "https://www.googleapis.com/auth/classroom.coursework.me",
    # Create and edit the Google Doc.
    "https://www.googleapis.com/auth/documents",
    # Share files this app created (and only those).
    "https://www.googleapis.com/auth/drive.file",
]


def _credentials() -> Credentials:
    creds = None
    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not CREDENTIALS_FILE.exists():
                raise SystemExit(
                    f"Missing {CREDENTIALS_FILE}. See README.md, step 2."
                )
            flow = InstalledAppFlow.from_client_secrets_file(
                str(CREDENTIALS_FILE), SCOPES
            )
            creds = flow.run_local_server(port=0)
        TOKEN_FILE.write_text(creds.to_json())
    return creds


_services: dict[str, object] = {}


def service(name: str, version: str):
    key = f"{name}:{version}"
    if key not in _services:
        _services[key] = build(name, version, credentials=_credentials())
    return _services[key]


def _paged(method, field: str, **kwargs) -> list[dict]:
    items: list[dict] = []
    token = None
    while True:
        resp = method(pageToken=token, **kwargs).execute()
        items.extend(resp.get(field, []))
        token = resp.get("nextPageToken")
        if not token:
            return items


# ---- Classroom ---------------------------------------------------------------

def list_courses() -> list[dict]:
    courses = _paged(
        service("classroom", "v1").courses().list,
        "courses",
        studentId="me",
        courseStates=["ACTIVE"],
    )
    return [{"id": c["id"], "name": c["name"], "section": c.get("section", "")}
            for c in courses]


def course_grades(course_id: str) -> list[dict]:
    classroom = service("classroom", "v1")
    work = _paged(
        classroom.courses().courseWork().list, "courseWork", courseId=course_id
    )
    subs = _paged(
        classroom.courses().courseWork().studentSubmissions().list,
        "studentSubmissions",
        courseId=course_id,
        courseWorkId="-",
        userId="me",
    )
    by_work = {s["courseWorkId"]: s for s in subs}
    rows = []
    for w in work:
        s = by_work.get(w["id"], {})
        due = w.get("dueDate")
        rows.append({
            "courseWorkId": w["id"],
            "title": w.get("title", ""),
            "maxPoints": w.get("maxPoints"),
            "grade": s.get("assignedGrade"),
            "draftGrade": s.get("draftGrade"),
            "state": s.get("state"),
            "late": s.get("late", False),
            "due": f"{due['year']}-{due['month']:02d}-{due['day']:02d}" if due else None,
        })
    return rows


def find_assignment(course_id: str, title_contains: str) -> list[dict]:
    work = _paged(
        service("classroom", "v1").courses().courseWork().list,
        "courseWork",
        courseId=course_id,
    )
    needle = title_contains.lower()
    return [{"courseWorkId": w["id"], "title": w["title"]}
            for w in work if needle in w.get("title", "").lower()]


def attach_and_turn_in(course_id: str, coursework_id: str, doc_id: str) -> str:
    subs_api = service("classroom", "v1").courses().courseWork().studentSubmissions()
    subs = subs_api.list(
        courseId=course_id, courseWorkId=coursework_id, userId="me"
    ).execute().get("studentSubmissions", [])
    if not subs:
        return "No submission found for you on that assignment."
    sub_id = subs[0]["id"]
    subs_api.modifyAttachments(
        courseId=course_id, courseWorkId=coursework_id, id=sub_id,
        body={"addAttachments": [{"driveFile": {"id": doc_id}}]},
    ).execute()
    subs_api.turnIn(
        courseId=course_id, courseWorkId=coursework_id, id=sub_id, body={}
    ).execute()
    return "Attached the doc and turned it in."


# ---- Docs / Drive ------------------------------------------------------------

def create_doc(title: str, text: str) -> dict:
    docs = service("docs", "v1")
    doc = docs.documents().create(body={"title": title}).execute()
    doc_id = doc["documentId"]
    if text:
        docs.documents().batchUpdate(
            documentId=doc_id,
            body={"requests": [{"insertText": {
                "endOfSegmentLocation": {}, "text": text}}]},
        ).execute()
    return {"documentId": doc_id,
            "url": f"https://docs.google.com/document/d/{doc_id}/edit"}


def share_doc(doc_id: str, email: str, role: str = "reader") -> str:
    service("drive", "v3").permissions().create(
        fileId=doc_id,
        body={"type": "user", "role": role, "emailAddress": email},
        sendNotificationEmail=True,
    ).execute()
    return f"Shared with {email} as {role}."
