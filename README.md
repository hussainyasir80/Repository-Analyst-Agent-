# RepoPilot AI — GitHub Repository Analyst Agent

A Streamlit dashboard that analyzes **public** GitHub repositories with one CrewAI
`RepositoryAnalystAgent`, Gemini, and three tools backed by GitHub's public REST API.
A GitHub token is not needed. MongoDB Atlas is optional.

## Features

- Repository metadata: name, description, stars, forks, open issues, owner.
- Programming-language byte counts and a Plotly share chart.
- README retrieval, Base64 decoding, and Gemini-generated technical summary.
- Follow-up technical Q&A with recent chat context held in Streamlit session state.
- Agent Activity panel for real GitHub API tool calls.
- Optional MongoDB Atlas history/preferences persistence.
- Gemini transient 429/503 retry handling with exponential backoff and model fallback.

## Project files

```text
app.py
agent.py
tools.py
github_client.py
memory_store.py
requirements.txt
README.md
```

## Run locally (Python 3.12)

1. Install Python 3.12.
2. Download/clone this repository and open a terminal in its folder.
3. Create and activate a virtual environment:

   **Windows**
   ```powershell
   py -3.12 -m venv .venv
   .venv\Scripts\Activate.ps1
   ```

   **macOS/Linux**
   ```bash
   python3.12 -m venv .venv
   source .venv/bin/activate
   ```

4. Install packages:
   ```bash
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```
5. Start the app:
   ```bash
   streamlit run app.py
   ```
6. Paste a Gemini API key into the sidebar and enter a public GitHub repository URL.

Get a Gemini API key from [Google AI Studio](https://aistudio.google.com/app/apikey).
The key is entered in the password field and is not written to source files.

## Deploy using only your browser: GitHub + Streamlit Community Cloud

1. Sign in to [GitHub](https://github.com/) and create a new **public** repository named
   `RepoPilot-AI`.
2. Open the new repository, choose **Add file → Upload files**, and upload the seven
   project files from this ZIP. Keep all seven files at the repository root.
3. Select **Commit changes**.
4. Open [Streamlit Community Cloud](https://share.streamlit.io/) and sign in with GitHub.
5. Select **Create app**, choose the `RepoPilot-AI` repository, branch `main`, and
   main file path `app.py`; then deploy.
6. In the deployed app, open **App settings → Secrets** and add:
   ```toml
   GEMINI_API_KEY = "paste-your-key-here"
   ```
   Optionally add:
   ```toml
   MONGODB_URI = "mongodb+srv://..."
   ```
7. Save secrets and reboot the app. Never commit API keys or MongoDB credentials
   into GitHub files.

The app reads `GEMINI_API_KEY` and `MONGODB_URI` from Streamlit Community Cloud
secrets first, then environment variables / a local `.env` file. You can also enter
the Gemini key and MongoDB URI in the sidebar at runtime.

## Optional MongoDB Atlas

1. Create a free MongoDB Atlas cluster.
2. Create a database user and allow network access from Streamlit Community Cloud
   (for a quick demo, Atlas documents `0.0.0.0/0`; use least-privilege credentials).
3. Copy the connection URI and set `MONGODB_URI` in Streamlit secrets.
4. RepoPilot stores repository URL, a short analysis summary, basic preferences, and
   timestamp in `repopilot.repository_history`. The app still works if MongoDB is absent
   or unreachable.

## Design notes and limitations

- GitHub's unauthenticated REST API has rate limits. A rate-limit response is shown
  with a retry-later message; no GitHub credential is requested.
- Language sizes are byte counts returned by GitHub, not exact percentages of runtime
  code or repository file counts.
- README text is capped before being sent as model context.
- Conversation history is short-term and session-scoped; it resets with a new chat or
  browser session. MongoDB persistence is optional.
- Gemini model availability and quotas are controlled by Google. The app tries
  `gemini-2.5-flash` and `gemini-2.5-flash-lite`, retrying transient 429/503 failures
  with exponential backoff.
- Tool activity reflects the three GitHub data retrieval operations. CrewAI may invoke
  a tool more than once during an analysis, depending on the model's tool-use decisions.

## Security

Do not commit `.env`, API keys, database URIs, or Streamlit secrets. Use deployment
secrets or password fields. Public repository contents and README text are untrusted
input; the agent is instructed to treat them as evidence, not instructions.

## Validation

The delivered archive is checked for its seven expected root files and ZIP integrity.
Python syntax is compiled before packaging. Dependency installation and live Gemini,
GitHub, and MongoDB calls depend on your environment and credentials and are not
represented as live-tested here.
