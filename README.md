# Jira AI Agent & Project Blueprint Generator

This project is a powerful Flask-based AI assistant that integrates **Google Gemini 2.0 Flash** with **Jira** and **Jira Service Management (JSM)**. It uses **LangGraph** to create a stateful agent capable of managing software projects, handling incidents, and even generating entire project structures (Epics, Stories, and Sprints) from a uploaded `.docx` document.

---

## 🚀 Features

* **Conversational Jira Agent**: Chat with your Jira instance to create, assign, transition, and comment on issues using natural language.
* **Incident Management**: Specialized tools for JSM to handle outages, production issues, and support tickets with automatic priority mapping.
* **Project Blueprinting**: Upload a `.docx` project requirements document, and the AI will automatically:
1. Parse the text.
2. Extract a project schema (Project Info, Sprints, Epics, Stories, and Sub-tasks).
3. Programmatically build the entire hierarchy in Jira.


* **Stateful Memory**: Powered by LangGraph's `InMemorySaver`, allowing the agent to remember context across a conversation thread.
* **Workflow Discovery**: Built-in tools to fetch available transitions dynamically so the AI never "guesses" status IDs.

---

## 🛠️ Architecture

The application follows a **ReAct (Reason + Act)** pattern:

1. **Agent Node**: The LLM analyzes the user query and decides which Jira tool to call.
2. **Tool Node**: Executes the Jira API call via the `jira-python` library.
3. **Router**: Checks if the LLM wants to call more tools or provide a final answer.

---

## 📋 Prerequisites

* Python 3.9+
* A Jira Cloud instance
* Jira API Token ([Get it here](https://id.atlassian.com/manage-profile/security/api-tokens))
* Google Gemini API Key (Vertex AI or AI Studio)

---

## ⚙️ Setup

1. **Clone the repository:**
```bash
git clone https://github.com/yourusername/jira-ai-agent.git
cd jira-ai-agent

```


2. **Install dependencies:**
```bash
pip install flask jira langgraph langchain-google-genai python-dotenv python-docx

```


3. **Configure Environment Variables:**
Create a `config.env` file in the root directory:
```env
JIRA_URL=https://your-domain.atlassian.net
JIRA_USERNAME=your-email@example.com
JIRA_API_TOKEN=your_jira_token
GOOGLE_API_KEY=your_gemini_api_key

```


4. **Run the application:**
```bash
python app.py

```



---

## 🔌 API Endpoints

| Endpoint | Method | Description |
| --- | --- | --- |
| `/` | `GET` | Renders the web interface. |
| `/jira_chat` | `POST` | Send a natural language query to the agent. |
| `/generate_project` | `POST` | Upload a `.docx` file to generate a full Jira project. |

---

## 📖 Usage Examples

### 1. Chatting with the Agent

**Request:**

```json
{
  "query": "Create a high priority bug in project PROJ about the login button not working",
  "userid": "user_123"
}

```

### 2. Generating a Project from a Document

1. Navigate to the UI at `http://127.0.0.1:5000`.
2. Upload your Project Requirement Document (`.docx`).
3. The agent will analyze the document, create the Project, setup the Scrum Board, create Sprints, and populate the backlog with Epics and Stories.

---

## 🛠️ Built With

* **[LangChain](https://github.com/langchain-ai/langchain)** - LLM Framework
* **[LangGraph](https://github.com/langchain-ai/langgraph)** - Orchestrating agentic workflows
* **[Flask](https://flask.palletsprojects.com/)** - Web server
* **[Jira-Python](https://jira.readthedocs.io/)** - Jira API interaction
* **[Google Gemini](https://ai.google.dev/)** - Core LLM reasoning

