"""An AI agent (Claude) that copies your Google Classroom grades into a Google Doc
and turns it in.

Usage:
    python agent.py "Copy all my grades into a doc and turn it in to the 'Grade Log' assignment in Biology"
    python agent.py --yes "..."   # skip the confirm prompts before sharing / turning in

Needs ANTHROPIC_API_KEY set (or an `ant auth login` sign-in).
"""

from __future__ import annotations

import argparse
import json
import os
import sys

import anthropic
from anthropic import beta_tool
from googleapiclient.errors import HttpError

import google_api

AUTO_YES = False

SYSTEM = """You copy a student's Google Classroom grades into a Google Doc and \
hand it in, using the tools you have.

- Copy grades exactly as the tools return them. Never invent, round or fill in a grade.
  If an assignment has no grade yet, write "not graded".
- Lay the doc out one class at a time: the class name as a heading line, then one line
  per assignment: title, grade / max points, due date. Plain text, no markdown symbols.
- If a tool returns an error, report it plainly; don't pretend the step worked.
- Finish with a short summary of what you did and the doc's link."""


def _call(fn, *args):
    try:
        return json.dumps(fn(*args))
    except HttpError as e:
        return json.dumps({"error": f"Google API {e.status_code}: {e.reason}"})


def _confirm(action: str) -> bool:
    if AUTO_YES:
        return True
    return input(f"\nAllow the agent to {action}? [y/N] ").strip().lower() == "y"


@beta_tool
def list_courses() -> str:
    """List the student's active Google Classroom courses (id, name, section)."""
    return _call(google_api.list_courses)


@beta_tool
def get_course_grades(course_id: str) -> str:
    """Get every assignment in a course with the student's grade, max points,
    submission state and due date.

    Args:
        course_id: The course id from list_courses.
    """
    return _call(google_api.course_grades, course_id)


@beta_tool
def find_assignment(course_id: str, title_contains: str) -> str:
    """Find assignments in a course whose title contains some text.

    Args:
        course_id: The course id from list_courses.
        title_contains: Text to match in the assignment title (case-insensitive).
    """
    return _call(google_api.find_assignment, course_id, title_contains)


@beta_tool
def create_google_doc(title: str, text: str) -> str:
    """Create a new Google Doc with the given title and plain-text body.
    Returns the documentId and url.

    Args:
        title: The doc's title.
        text: The full body text. Use newlines between lines.
    """
    return _call(google_api.create_doc, title, text)


@beta_tool
def share_google_doc(document_id: str, email: str) -> str:
    """Share a doc this agent created with someone (view access), emailing them a link.

    Args:
        document_id: The documentId from create_google_doc.
        email: Who to share it with, e.g. the teacher's email.
    """
    if not _confirm(f"share the doc with {email}"):
        return "The user declined sharing."
    return _call(google_api.share_doc, document_id, email)


@beta_tool
def turn_in_doc(course_id: str, coursework_id: str, document_id: str) -> str:
    """Attach the doc to an assignment and turn it in.

    Args:
        course_id: The course id.
        coursework_id: The assignment id (from find_assignment).
        document_id: The documentId from create_google_doc.
    """
    if not _confirm("attach the doc and turn in that assignment"):
        return "The user declined turning it in."
    try:
        return json.dumps(
            google_api.attach_and_turn_in(course_id, coursework_id, document_id))
    except HttpError as e:
        if e.status_code == 403:
            return json.dumps({"error": (
                "Google only lets an app turn in assignments that the same app created, "
                "so this one has to be turned in by hand. Give the user the doc link and "
                "tell them to attach it and click Turn in in Classroom.")})
        return json.dumps({"error": f"Google API {e.status_code}: {e.reason}"})


def main() -> None:
    global AUTO_YES
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("task", nargs="?",
                        default="Copy all my grades from every class into a new Google Doc "
                                "titled 'My Grades' and give me the link.")
    parser.add_argument("--yes", action="store_true",
                        help="don't ask before sharing or turning in")
    args = parser.parse_args()
    AUTO_YES = args.yes

    if not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("Set ANTHROPIC_API_KEY to your Claude API key. See README.md.")
    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
    runner = client.beta.messages.tool_runner(
        model="claude-opus-5-5",
        max_tokens=16000,
        system=SYSTEM,
        tools=[list_courses, get_course_grades, find_assignment,
               create_google_doc, share_google_doc, turn_in_doc],
        messages=[{"role": "user", "content": args.task}],
        # If a request is ever declined by a safety check, retry on a fallback model.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )

    final = None
    for message in runner:
        final = message
        for block in message.content:
            if block.type == "tool_use":
                print(f"-> {block.name}({json.dumps(block.input)[:120]})")
    if final is None:
        return
    if final.stop_reason == "refusal":
        print("The model declined this request.")
        return
    print()
    for block in final.content:
        if block.type == "text":
            print(block.text)


if __name__ == "__main__":
    main()
