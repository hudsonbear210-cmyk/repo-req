"""An AI agent that copies your Google Classroom grades into a Google Doc
and turns it in. The AI runs through your FreeLLMAPI server.

Usage:
    python agent.py "Copy all my grades into a doc and turn it in to the 'Grade Log' assignment in Biology"
    python agent.py --yes "..."   # skip the confirm prompts before sharing / turning in

Environment:
    FREELLMAPI_KEY       your unified key (freellmapi-...)  [required]
    FREELLMAPI_BASE_URL  default http://localhost:3001/v1
    FREELLMAPI_MODEL     default "auto"
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from googleapiclient.errors import HttpError
from openai import OpenAI

import google_api

MAX_STEPS = 40
AUTO_YES = False

SYSTEM = """You copy a student's Google Classroom grades into a Google Doc and \
hand it in, using the tools you have.

- Copy grades exactly as the tools return them. Never invent, round or fill in a grade.
  If an assignment has no grade yet, write "not graded".
- Lay the doc out one class at a time: the class name as a heading line, then one line
  per assignment: title, grade / max points, due date. Plain text, no markdown symbols.
- If a tool returns an error, report it plainly; don't pretend the step worked.
- Finish with a short summary of what you did and the doc's link."""


def _confirm(action: str) -> bool:
    if AUTO_YES:
        return True
    return input(f"\nAllow the agent to {action}? [y/N] ").strip().lower() == "y"


def _share(document_id: str, email: str):
    if not _confirm(f"share the doc with {email}"):
        return "The user declined sharing."
    return google_api.share_doc(document_id, email)


def _turn_in(course_id: str, coursework_id: str, document_id: str):
    if not _confirm("attach the doc and turn in that assignment"):
        return "The user declined turning it in."
    try:
        return google_api.attach_and_turn_in(course_id, coursework_id, document_id)
    except HttpError as e:
        if e.status_code == 403:
            return {"error": (
                "Google only lets an app turn in assignments that the same app created, "
                "so this one has to be turned in by hand. Give the user the doc link and "
                "tell them to attach it and click Turn in in Classroom.")}
        raise


def _tool(name, description, fn, **params):
    """Build an OpenAI-style tool definition plus its handler."""
    return {
        "def": {"type": "function", "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": {k: {"type": "string", "description": v}
                               for k, v in params.items()},
                "required": list(params),
            },
        }},
        "fn": fn,
    }


TOOLS = {t["def"]["function"]["name"]: t for t in [
    _tool("list_courses",
          "List the student's active Google Classroom courses (id, name, section).",
          google_api.list_courses),
    _tool("get_course_grades",
          "Get every assignment in a course with the student's grade, max points, "
          "submission state and due date.",
          google_api.course_grades,
          course_id="The course id from list_courses."),
    _tool("find_assignment",
          "Find assignments in a course whose title contains some text.",
          google_api.find_assignment,
          course_id="The course id from list_courses.",
          title_contains="Text to match in the assignment title (case-insensitive)."),
    _tool("create_google_doc",
          "Create a new Google Doc with a title and plain-text body. "
          "Returns the documentId and url.",
          google_api.create_doc,
          title="The doc's title.",
          text="The full body text, with newlines between lines."),
    _tool("share_google_doc",
          "Share a doc this agent created with someone (view access), emailing them a link.",
          _share,
          document_id="The documentId from create_google_doc.",
          email="Who to share it with, e.g. the teacher's email."),
    _tool("turn_in_doc",
          "Attach the doc to an assignment and turn it in.",
          _turn_in,
          course_id="The course id.",
          coursework_id="The assignment id (from find_assignment).",
          document_id="The documentId from create_google_doc."),
]}


def run_tool(name: str, raw_args: str) -> str:
    tool = TOOLS.get(name)
    if tool is None:
        return json.dumps({"error": f"Unknown tool {name}"})
    try:
        args = json.loads(raw_args or "{}")
    except json.JSONDecodeError:
        return json.dumps({"error": "Arguments were not valid JSON."})
    try:
        return json.dumps(tool["fn"](**args))
    except TypeError as e:
        return json.dumps({"error": f"Bad arguments: {e}"})
    except HttpError as e:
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

    key = os.environ.get("FREELLMAPI_KEY")
    if not key:
        sys.exit("Set FREELLMAPI_KEY to your freellmapi-... key. See README.md.")
    client = OpenAI(
        base_url=os.environ.get("FREELLMAPI_BASE_URL", "http://localhost:3001/v1"),
        api_key=key,
    )
    model = os.environ.get("FREELLMAPI_MODEL", "auto")

    messages = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": args.task}]
    tool_defs = [t["def"] for t in TOOLS.values()]

    for _ in range(MAX_STEPS):
        resp = client.chat.completions.create(
            model=model, messages=messages, tools=tool_defs, tool_choice="auto",
        )
        msg = resp.choices[0].message
        if not msg.tool_calls:
            print("\n" + (msg.content or "(no reply)"))
            return
        messages.append({
            "role": "assistant",
            "content": msg.content,
            "tool_calls": [{"id": c.id, "type": "function",
                            "function": {"name": c.function.name,
                                         "arguments": c.function.arguments}}
                           for c in msg.tool_calls],
        })
        for call in msg.tool_calls:
            print(f"-> {call.function.name}({call.function.arguments[:120]})")
            messages.append({"role": "tool", "tool_call_id": call.id,
                             "content": run_tool(call.function.name,
                                                 call.function.arguments)})
    print(f"\nStopped after {MAX_STEPS} steps without finishing.")


if __name__ == "__main__":
    main()
