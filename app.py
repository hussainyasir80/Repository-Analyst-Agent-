"""RepoPilot AI — Streamlit GitHub repository analyst."""
from __future__ import annotations

import os
from datetime import datetime

import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv

from agent import RepositoryAnalystAgent
from github_client import GitHubAPIError, GitHubClient, parse_repo_url
from memory_store import MemoryStore

load_dotenv()
st.set_page_config(page_title="RepoPilot AI", page_icon="🐙", layout="wide")


def configured_secret(name: str, default: str = "") -> str:
    """Read Streamlit Community Cloud secrets first, then environment/.env."""
    try:
        value = st.secrets.get(name, default)
        if value:
            return str(value)
    except Exception:
        pass
    return os.getenv(name, default)

st.markdown("""
<style>
.stApp {background: #0d1117; color: #e6edf3;}
[data-testid="stSidebar"] {background: #161b22;}
.hero {padding: 1.1rem 1.4rem; border: 1px solid #30363d; border-radius: 14px;
       background: linear-gradient(120deg,#161b22,#1f2937); margin-bottom: 1rem;}
.hero h1 {margin:0;color:#f0f6fc;font-size:2rem;}
.hero p {color:#8b949e;margin:.35rem 0 0;}
.metric-card {background:#161b22;border:1px solid #30363d;border-radius:12px;padding:1rem;}
.metric-label {color:#8b949e;font-size:.85rem;}
.metric-value {color:#f0f6fc;font-size:1.6rem;font-weight:700;}
.small-muted {color:#8b949e;font-size:.82rem;}
div.stButton > button {border-radius:9px;}
</style>
""", unsafe_allow_html=True)

if "messages" not in st.session_state:
    st.session_state.messages = []
if "analysis" not in st.session_state:
    st.session_state.analysis = None
if "repo_url" not in st.session_state:
    st.session_state.repo_url = ""
if "activity" not in st.session_state:
    st.session_state.activity = []


def log_activity(tool: str, status: str) -> None:
    st.session_state.activity.append({
        "time": datetime.now().strftime("%H:%M:%S"),
        "tool": tool,
        "status": status,
    })


def format_bytes(value: int) -> str:
    return f"{value / 1024:.1f} KB" if value >= 1024 else f"{value} B"


with st.sidebar:
    st.markdown("## 🐙 RepoPilot AI")
    st.caption("Your GitHub repository analyst")
    api_key = st.text_input("Gemini API key", type="password", value=configured_secret("GEMINI_API_KEY"),
                            help="Stored only in this Streamlit session unless configured as a deployment secret.")
    st.caption("Get a key from Google AI Studio. Never commit it to GitHub.")
    if st.button("Validate Gemini key", use_container_width=True):
        if not api_key.strip():
            st.error("Enter a Gemini API key first.")
        else:
            try:
                from litellm import completion
                completion(
                    model="gemini/gemini-2.5-flash",
                    messages=[{"role": "user", "content": "Reply with OK."}],
                    api_key=api_key.strip(),
                    max_tokens=5,
                    timeout=20,
                )
                st.success("Gemini API key validated.")
            except Exception as exc:
                st.error(f"Gemini key validation failed: {str(exc)[:300]}")
    mongo_uri = st.text_input("MongoDB Atlas URI (optional)", type="password",
                              value=configured_secret("MONGODB_URI"))
    if st.button("New Chat", use_container_width=True):
        st.session_state.messages = []
        st.rerun()
    if st.button("Clear Analysis", use_container_width=True):
        st.session_state.analysis = None
        st.session_state.repo_url = ""
        st.session_state.messages = []
        st.session_state.activity = []
        st.rerun()
    st.divider()
    st.markdown("### Agent Activity")
    if st.session_state.activity:
        for item in reversed(st.session_state.activity[-12:]):
            st.markdown(f"`{item['time']}` **{item['tool']}** — {item['status']}")
    else:
        st.caption("Tool executions will appear here.")

st.markdown('<div class="hero"><h1>🐙 RepoPilot AI</h1><p>Understand any public GitHub repository with an AI-powered technical analyst.</p></div>', unsafe_allow_html=True)
repo_url = st.text_input("GitHub repository URL", value=st.session_state.repo_url,
                         placeholder="https://github.com/owner/repository")
col_analyze, col_hint = st.columns([1, 3])
with col_analyze:
    analyze_clicked = st.button("🔍 Analyze Repository", type="primary", use_container_width=True)
with col_hint:
    st.markdown('<p class="small-muted">Public repositories only · No GitHub token required</p>', unsafe_allow_html=True)

if analyze_clicked:
    try:
        owner, repo = parse_repo_url(repo_url)
        if not api_key.strip():
            st.error("Add your Gemini API key in the sidebar before analyzing.")
        else:
            with st.spinner("Fetching GitHub data and asking RepositoryAnalystAgent…"):
                client = GitHubClient()
                log_activity("repository_info", "Running")
                info = client.get_repository(owner, repo)
                log_activity("repository_info", "Completed")
                log_activity("language_analyzer", "Running")
                languages = client.get_languages(owner, repo)
                log_activity("language_analyzer", "Completed")
                log_activity("readme_reader", "Running")
                readme = client.get_readme(owner, repo)
                log_activity("readme_reader", "Completed")
                analyst = RepositoryAnalystAgent(api_key, log_activity)
                context = f"Repository: {info}\nLanguages: {languages}\nREADME:\n{readme[:18000]}"
                summary = analyst.answer(repo_url, "Summarize this repository using the fetched repository details, languages, and README. Explain its technical purpose.", context)
                st.session_state.analysis = {"info": info, "languages": languages, "readme": readme,
                                              "summary": summary, "context": context}
                st.session_state.repo_url = repo_url
                st.session_state.messages = [{"role": "assistant", "content": summary}]
                store = MemoryStore(mongo_uri or None)
                store.save_analysis(repo_url, summary, {"preferred_detail": "technical"})
            st.success("Repository analysis complete.")
    except (ValueError, GitHubAPIError, RuntimeError) as exc:
        st.error(str(exc))
    except Exception as exc:
        st.error(f"Unexpected error: {exc}")

analysis = st.session_state.analysis
if analysis:
    info = analysis["info"]
    st.markdown(f"### [{info['name']}]({info['html_url']})")
    st.write(info["description"])
    metrics = st.columns(4)
    for column, label, value in zip(metrics, ("Stars", "Forks", "Open issues", "Owner"),
                                    (f"{info['stars']:,}", f"{info['forks']:,}", f"{info['open_issues']:,}", info["owner"])):
        with column:
            st.markdown(f'<div class="metric-card"><div class="metric-label">{label}</div><div class="metric-value">{value}</div></div>', unsafe_allow_html=True)
    left, right = st.columns([1, 1])
    with left:
        st.markdown("### Programming languages")
        languages = analysis["languages"]
        if languages:
            language_df = pd.DataFrame([{"Language": k, "Bytes": v} for k, v in languages.items()])
            fig = px.pie(language_df, names="Language", values="Bytes", hole=0.48,
                         template="plotly_dark", title="Language share by bytes")
            fig.update_layout(paper_bgcolor="#0d1117", plot_bgcolor="#0d1117", margin=dict(t=45,b=10,l=10,r=10))
            st.plotly_chart(fig, use_container_width=True)
            st.dataframe(language_df.assign(Usage=language_df["Bytes"].map(format_bytes))[["Language", "Usage"]],
                         hide_index=True, use_container_width=True)
        else:
            st.info("GitHub did not report language data for this repository.")
    with right:
        st.markdown("### AI technical overview")
        st.markdown(analysis["summary"])
        with st.expander("README source"):
            st.markdown(analysis["readme"][:18000])
    st.divider()
    st.markdown("### Ask the repository analyst")
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
    prompt = st.chat_input("Ask about architecture, setup, dependencies, or implementation…")
    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        try:
            with st.chat_message("assistant"):
                with st.spinner("RepositoryAnalystAgent is checking…"):
                    analyst = RepositoryAnalystAgent(api_key, log_activity)
                    history = "\n".join(
                        f"{m['role']}: {m['content']}" for m in st.session_state.messages[-8:]
                    )
                    answer = analyst.answer(st.session_state.repo_url, prompt, analysis["context"] + "\nConversation:\n" + history)
                    st.markdown(answer)
            st.session_state.messages.append({"role": "assistant", "content": answer})
        except Exception as exc:
            st.error(f"Could not answer this question: {exc}")
else:
    st.info("Enter a public GitHub repository URL and select **Analyze Repository** to begin.")
    st.markdown("#### What RepoPilot can do")
    c1, c2, c3 = st.columns(3)
    c1.markdown("**Repository facts**\n\nStars, forks, issues, owner and description.")
    c2.markdown("**Language breakdown**\n\nGitHub language byte counts and a share chart.")
    c3.markdown("**Technical understanding**\n\nREADME-based overview and follow-up Q&A.")

st.caption("RepoPilot AI · GitHub public REST API · Gemini via CrewAI")
