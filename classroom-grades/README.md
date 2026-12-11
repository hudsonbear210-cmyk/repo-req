# Classroom grades agent

An AI agent (run through your FreeLLMAPI server) that reads your grades from Google Classroom, writes them
into a Google Doc, and shares or turns in that doc.

## Setup

1. **Install Python 3.10+** from python.org (tick "Add Python to PATH"), then:

   ```
   cd classroom-grades
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. **Google sign-in (one time).** In the Google Cloud Console
   (console.cloud.google.com):
   - Create a project.
   - Under "APIs & Services > Library", enable **Google Classroom API**,
     **Google Docs API** and **Google Drive API**.
   - Under "OAuth consent screen", choose External and add your school
     email as a test user.
   - Under "Credentials", create an **OAuth client ID** of type **Desktop app**,
     download the JSON and save it here as `credentials.json`.

3. **FreeLLMAPI:** start your FreeLLMAPI server, then set your key (PowerShell):

   ```
   $env:FREELLMAPI_KEY = "freellmapi-..."
   # optional:
   $env:FREELLMAPI_BASE_URL = "http://localhost:3001/v1"   # the default
   $env:FREELLMAPI_MODEL = "auto"                          # or a specific model id
   ```

   If the agent gets lost partway through, pin a strong model that handles
   tool calls well instead of `auto`. `auto` can switch models when one hits
   its free daily limit, and results get worse late in the day.

## Run

```
python agent.py "Copy all my grades into a doc called 'Grade Log' and share it with teacher@school.org"
```

The first run opens a browser for Google sign-in. Before sharing or turning
anything in, the agent asks you to confirm; pass `--yes` to skip that.

## Known limits

- **Turning in:** Google only lets an app turn in an assignment that the same
  app created. For your teacher's assignment the agent will make the doc and
  give you the link; attach it and click Turn in yourself, or have the
  agent share the doc with your teacher instead.
- **School accounts:** some school Google admins block apps like this. If
  sign-in says the app is blocked, your school's IT has to allow it.
