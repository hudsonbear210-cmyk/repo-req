# Classroom grades agent

An AI agent (Claude) that reads your grades from Google Classroom, writes them
into a Google Doc, and shares or turns in that doc.

Steps 1, 3 and "Run" differ between Windows and macOS; pick your section.
Step 2 is the same everywhere.

## 1. Install Python and the packages

### Windows

1. Install Python 3.10 or newer from python.org. In the installer, tick
   **"Add Python to PATH"**. (Or in PowerShell:
   `winget install Python.Python.3.12`.)
2. Open **PowerShell** in the `classroom-grades` folder and run:

   ```powershell
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```

   If PowerShell says running scripts is disabled, run this once, then
   try `activate` again:

   ```powershell
   Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
   ```

### macOS

1. Install Python 3.10 or newer from python.org, or with Homebrew:
   `brew install python`. (The `python3` that comes with macOS may be too old;
   check with `python3 --version`.)
2. Open **Terminal** in the `classroom-grades` folder and run:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

## 2. Google sign-in (one time, any OS)

In the Google Cloud Console (console.cloud.google.com):

- Create a project.
- Under "APIs & Services > Library", enable **Google Classroom API**,
  **Google Docs API** and **Google Drive API**.
- Under "OAuth consent screen", choose External and add your school
  email as a test user.
- Under "Credentials", create an **OAuth client ID** of type **Desktop app**,
  download the JSON and save it in the `classroom-grades` folder as
  `credentials.json`.

## 3. Set your Claude API key

Create a key at console.anthropic.com.

### Windows (PowerShell)

```powershell
$env:ANTHROPIC_API_KEY = "sk-ant-..."
```

That lasts until you close the window. To keep it for good:
`setx ANTHROPIC_API_KEY "sk-ant-..."`, then open a new PowerShell window.

### macOS (Terminal)

```bash
export ANTHROPIC_API_KEY="sk-ant-..."
```

That lasts until you close the window. To keep it for good:
`echo 'export ANTHROPIC_API_KEY="sk-ant-..."' >> ~/.zshrc`, then open a new
Terminal window.

## Run

Each time, open a terminal in the `classroom-grades` folder, turn on the
virtual environment, and run the agent.

### Windows (PowerShell)

```powershell
.venv\Scripts\activate
python agent.py "Copy all my grades into a doc called 'Grade Log' and share it with teacher@school.org"
```

### macOS (Terminal)

```bash
source .venv/bin/activate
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
- **Cost:** each run uses your Anthropic account and is billed per use.
