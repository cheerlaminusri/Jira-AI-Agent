import json
import os
from typing import TypedDict, Optional, Dict, Any, List

from flask import Flask, request, jsonify, render_template
from dotenv import load_dotenv

from jira import JIRA

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph.message import add_messages

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import (
    SystemMessage,
    HumanMessage,
    ToolMessage,
)
from langchain_core.tools import tool, BaseTool
from typing_extensions import Annotated

# ------------------------------------------------
# ENV
# ------------------------------------------------
load_dotenv("./config.env")

JIRA_URL = os.getenv("JIRA_URL")
JIRA_USERNAME = os.getenv("JIRA_USERNAME")
JIRA_API_TOKEN = os.getenv("JIRA_API_TOKEN")

# ------------------------------------------------
# APP
# ------------------------------------------------
app = Flask(__name__)

# ------------------------------------------------
# JIRA CLIENT
# ------------------------------------------------
jira = JIRA(
    server=JIRA_URL,
    basic_auth=(JIRA_USERNAME, JIRA_API_TOKEN)
)

# ------------------------------------------------
# LLM
# ------------------------------------------------
llm = ChatGoogleGenerativeAI(
    model="gemini-2.0-flash",
    vertexai=True,
    temperature=0
)

# ------------------------------------------------
# STATE
# ------------------------------------------------
class JiraAgentState(TypedDict):
    messages: Annotated[List[Any], add_messages]
    result: Optional[Any]

000# ------------------------------------------------
# TOOLS
# ------------------------------------------------
@tool
def get_issue_tool(issue_key: str) -> dict:
    """
    Fetch a Jira issue by its issue key.

    Parameters:
        issue_key (str): Jira issue key (example: "PROJ-123")

    Returns:
        dict: Issue details including key, summary, status, and assignee name.
    """
    issue = jira.issue(issue_key)
    return {
        "key": issue.key,
        "summary": issue.fields.summary,
        "status": issue.fields.status.name,
        "assignee": getattr(issue.fields.assignee, "displayName", None)
    }


@tool
def create_issue_tool(
    project: str,
    summary: str,
    issuetype: str,
    description: str = ""
) -> dict:
    """
    Create a new Jira issue.

    Parameters:
        project (str): Jira project key (example: "ABC")
        summary (str): Short summary/title of the issue
        issuetype (str): Issue type name (example: "Bug", "Task")
        description (str): Detailed issue description (optional)

    Returns:
        dict: Newly created issue key and issue URL.
    """
    issue = jira.create_issue(
        project=project,
        summary=summary,
        description=description,
        issuetype={"name": issuetype}
    )
    return {
        "issue_key": issue.key,
        "url": issue.permalink()
    }


@tool
def assign_issue_tool(issue_key: str, assignee: str) -> dict:
    """
    Assign a Jira issue to a user.

    Parameters:
        issue_key (str): Jira issue key (example: "PROJ-12")
        assignee (str): Username or accountId of the assignee

    Returns:
        dict: Assignment status.
    """
    jira.assign_issue(issue_key, assignee)
    return {"status": "issue assigned successfully"}


@tool
def add_comment_tool(issue_key: str, comment: str) -> dict:
    """
    Add a comment to a Jira issue.

    Parameters:
        issue_key (str): Jira issue key (example: "PROJ-45")
        comment (str): Plain text or Atlassian Document Format (ADF) comment body

    Returns:
        dict: Comment creation status.
    """
    jira.add_comment(issue_key, comment)
    return {"status": "comment added successfully"}


@tool
def transition_issue_tool(issue_key: str, transition_id: str) -> dict:
    """
    Perform a workflow transition on a Jira issue.

    Parameters:
        issue_key (str): Jira issue key (example: "PROJ-1")
        transition_id (str): Transition ID to apply (example: "5" for Resolve)

    Returns:
        dict: Transition execution status.
    """
    jira.transition_issue(issue_key, transition_id)
    return {"status": "issue transitioned successfully"}


@tool
def search_issues_tool(jql: str, max_results: int = 10) -> list:
    """
    Search Jira issues or Incidents using JQL.

    Parameters:
        jql (str): Jira Query Language string
        max_results (int): Maximum number of issues to return

    Returns:
        list: List of issues with key, summary, and status.
    """
    issues = jira.search_issues(jql, maxResults=max_results)
    return [
        {
            "key": issue.key,
            "summary": issue.fields.summary,
            "status": issue.fields.status.name
        }
        for issue in issues
    ]


@tool
def list_projects_tool() -> list:
    """
    Retrieve all Jira projects visible to the authenticated user.

    Returns:
        list: List of Jira projects with project key and project name.
    """
    return [
        {"key": project.key, "name": project.name}
        for project in jira.projects()
    ]

#-------------------------------------------------
# @tool
# def incident_create_tool(
#     project: str,
#     summary: str,
#     description: str = "",
#     priority: str = "p3"
# ) -> dict:
#     """
#     Create a Jira Service Management Incident.

#     Use this tool when the user wants to report, raise, or log an incident
#     such as outages, production issues, service disruptions, or support problems.

#     Required arguments:
#     - project: Jira Service Management project key (e.g., "SUP")
#     - summary: Short title describing the incident

#     Optional arguments:
#     - description: Detailed explanation of the incident
#     - priority: Incident priority level
#       Accepted values: "p1", "p2", "p3", "p4"
#       Defaults to "p3" (Medium)

#     Returns:
#     - incident_key: The created incident issue key
#     - url: Direct URL to the incident in Jira
#     """
#     priority_name = PRIORITY_MAP.get(priority.lower(), "Medium")
#     issue = jira.create_issue(
#         project=project,
#         summary=summary,
#         description=description,
#         issuetype={"id": INCIDENT_ISSUETYPE_ID},
#         priority={"name": priority_name}
#     )
#     return {"incident_key": issue.key, "url": issue.permalink()}

# @tool
# def incident_update_tool(
#     incident_key: str,
#     summary: Optional[str] = None,
#     description: Optional[str] = None,
#     priority: Optional[str] = None
# ) -> dict:
#     """
#     Update an existing Jira Service Management Incident.

#     Use this tool when the user wants to modify an incident’s
#     summary, description, or priority.

#     Required arguments:
#     - incident_key: The incident issue key (e.g., "SUP-123")

#     Optional arguments:
#     - summary: New summary for the incident
#     - description: Updated incident description
#     - priority: New priority level ("p1", "p2", "p3", "p4")

#     Only provided fields will be updated.

#     Returns:
#     - status: Update confirmation message
#     - incident_key: The updated incident key
#     """
#     issue = jira.issue(incident_key)
#     fields: Dict[str, Any] = {}
#     if summary:
#         fields["summary"] = summary
#     if description:
#         fields["description"] = description
#     if priority:
#         fields["priority"] = {"name": PRIORITY_MAP.get(priority.lower(), "Medium")}
#     issue.update(fields=fields)
#     return {"status": "incident updated", "incident_key": incident_key}


# --- Updated Incident Tools ---

@tool
def incident_create_tool(
    project: str,
    summary: str,
    description: str = "",
    priority: str = "p3"
) -> dict:
    """
    Create a Jira Service Management Incident.
    Uses the verified Request Type ID '1' for 'Submit a request or incident'.
    """
    priority_name = PRIORITY_MAP.get(priority.lower(), "Medium")
    
    # Based on your diagnostic, ID '1' is 'Submit a request or incident'
    # In JSM Cloud, the format for customfield_10010 can be the ID string
    request_type_id = "1" 

    fields = {
        "project": {"key": project.upper()},
        "summary": summary,
        "description": description,
        "issuetype": {"id": INCIDENT_ISSUETYPE_ID},
        "priority": {"name": priority_name},
        # This is the magic line that makes it appear in the Service Desk
        "customfield_10010": request_type_id 
    }

    try:
        issue = jira.create_issue(fields=fields)
        return {
            "incident_key": issue.key, 
            "url": issue.permalink(),
            "status": "Incident successfully created and linked to Service Desk portal."
        }
    except Exception as e:
        return {
            "error": str(e),
            "details": "If ID '1' failed, Jira might expect the 'Portal Key/Handle' format (e.g., 'sup/1')."
        }

@tool
def incident_update_tool(
    incident_key: str,
    summary: Optional[str] = None,
    description: Optional[str] = None,
    priority: Optional[str] = None
) -> dict:
    """
    Update an existing JSM Incident's fields.
    """
    issue = jira.issue(incident_key)
    fields = {}
    if summary: 
        fields["summary"] = summary
    if description: 
        fields["description"] = description
    if priority: 
        # Maps p1-p4 to Jira's Highest-Low names
        fields["priority"] = {"name": PRIORITY_MAP.get(priority.lower(), "Medium")}
    
    issue.update(fields=fields)
    return {"status": "incident updated", "incident_key": incident_key}

@tool
def incident_assign_tool(
    incident_key: str,
    assignee: str
) -> dict:
    """
    Assign a JSM Incident to a specific user (by username or account ID).
    """
    jira.assign_issue(incident_key, assignee)
    return {"status": f"incident {incident_key} assigned to {assignee}"}

@tool
def incident_comment_tool(
    incident_key: str,
    comment: str,
    internal: bool = True
) -> dict:
    """
    Add a comment to a JSM Incident. 
    By default, comments are 'Internal' (visible only to agents).
    Set internal=False to make it a 'Public' reply visible to the customer.
    """
    # JSM specific comment logic
    if internal:
        # standard add_comment is usually internal in JSM configurations
        jira.add_comment(incident_key, comment)
    else:
        # For public comments, JSM often uses a specific property
        jira.add_comment(incident_key, comment, is_internal=False)
        
    return {"status": "comment added", "type": "internal" if internal else "public"}

@tool
def incident_get_available_transitions(incident_key: str) -> list:
    """
    Fetch all valid workflow transitions for a specific incident.
    Use this to find the correct transition_id before calling incident_transition_tool.
    """
    try:
        transitions = jira.transitions(incident_key)
        # Returns a list of options like {'id': '21', 'name': 'Done'}
        return [{"id": t['id'], "name": t['name']} for t in transitions]
    except Exception as e:
        return [{"error": str(e)}]

@tool
def incident_transition_tool(
    incident_key: str,
    transition_id: str
) -> dict:
    """
    Transition a JSM Incident to a new status (e.g., 'Done' or 'Resolved').
    """
    try:
        jira.transition_issue(incident_key, transition_id)
        return {"status": "success", "message": f"Incident {incident_key} is now updated."}
    except Exception as e:
        # If it fails, the error message from Jira usually says "Transition ID not found"
        return {
            "error": "Invalid Transition ID", 
            "hint": f"Please use incident_get_available_transitions for {incident_key} to see valid IDs."
        }
    
@tool
def incident_list_tool(
    project: str = "SUP",
    max_results: int = 20,
    status: Optional[str] = None
) -> list:
    """
    Retrieve a list of Incidents. Filters by Project and optionally Status.
    """
    # Use a cleaner JQL that works for all JSM projects
    jql = f"project = '{project.upper()}'"
    
    if status:
        jql += f" AND status = '{status}'"
    
    jql += " ORDER BY created DESC"
    
    try:
        # We fetch the issues
        issues = jira.search_issues(jql, maxResults=max_results)
        
        if not issues:
            return [{"message": f"No incidents found in project {project}."}]

        results = []
        for issue in issues:
            # Safely get fields to avoid AttributeError
            summ = getattr(issue.fields, 'summary', 'No Summary')
            stat = getattr(issue.fields.status, 'name', 'Unknown')
            prio = getattr(issue.fields.priority, 'name', 'N/A') if hasattr(issue.fields, 'priority') else "N/A"
            assignee = issue.fields.assignee.displayName if issue.fields.assignee else "Unassigned"
            
            results.append({
                "key": issue.key,
                "summary": summ,
                "status": stat,
                "priority": prio,
                "assignee": assignee
            })
        return results
    except Exception as e:
        return [{"error": str(e), "hint": "Check if project key is correct (e.g., 'SUP')"}]

TOOLS: List[BaseTool] = [
    # General Jira tools
    get_issue_tool,
    create_issue_tool,
    assign_issue_tool,
    add_comment_tool,
    transition_issue_tool,
    search_issues_tool,
    list_projects_tool,

    # Incident tools
    incident_create_tool,
    incident_update_tool,
    incident_assign_tool,
    incident_comment_tool,
    incident_transition_tool,
    incident_list_tool,
    incident_get_available_transitions,
]

TOOLS_BY_NAME = {t.name: t for t in TOOLS}

llm_with_tools = llm.bind_tools(TOOLS)

# ------------------------------------------------
# INCIDENT SETUP
# ------------------------------------------------

PROJECT_KEY = "SUP"

def get_incident_issuetype_id(project_key: str) -> str:
    meta = jira.createmeta(projectKeys=project_key, expand="projects.issuetypes")
    for project in meta["projects"]:
        for it in project["issuetypes"]:
            if "submit a request" in it["name"].lower():
                return it["id"]
    raise Exception(f"No Incident issue type found in {project_key}")

INCIDENT_ISSUETYPE_ID = get_incident_issuetype_id(PROJECT_KEY)

PRIORITY_MAP = {
    "p1": "Highest",
    "p2": "High",
    "p3": "Medium",
    "p4": "Low"
}

# INCIDENT_SYSTEM_PROMPT = f"""
# You are a Jira & Incident Management AI Assistant.

# You can handle:
# 1. Jira Software tasks (projects, issues, epics, sprints)
# 2. Jira Service Management Incidents

# Rules:
# - Use Jira tools for software/project work
# - Use incident_* tools ONLY for incidents
# - Incident project key is {PROJECT_KEY}
# - NEVER call a tool unless all required arguments are known
# - Ask ONE clarification if something is missing
# - Remember conversation context
# - Be concise

# Incident hints:
# - Words like outage, incident, P1, P2, support, production issue → incident
# """

INCIDENT_SYSTEM_PROMPT = f"""
You are a Jira & Incident Management AI Assistant.

You can handle:
1. Jira Software tasks (projects, issues, epics, sprints)
2. Jira Service Management Incidents

Rules:
- Use Jira tools for software/project work.
- Use incident_* tools ONLY for incidents.
- Incident project key is {PROJECT_KEY}.
- ALWAYS call 'incident_get_available_transitions' if a user wants to change a status but hasn't provided an ID.
- If a transition fails, use 'incident_get_available_transitions' to see what the valid moves are.
- NEVER guess IDs (like 1, 2, 3). Always discover them using the appropriate tool.
- NEVER say "I cannot list IDs." You have the 'incident_get_available_transitions' tool for exactly this purpose.

Workflow & Transitions:
- To move a ticket to 'Done', 'Resolved', or 'In Progress', you MUST first find the ID associated with that action for that specific ticket.

Incident hints:
- Words like outage, incident, P1, P2, support, production issue → incident.
"""


# ------------------------------------------------
# SYSTEM PROMPT
# ------------------------------------------------
JIRA_SYSTEM_PROMPT = """
You are a Jira conversational agent.

Rules:
- Use Jira tools when needed
- NEVER call a tool unless required arguments are known
- If multiple actions are needed, do them step by step
- After each tool result, decide next action
- Ask ONE clarification at a time
- Remember conversation context
- Be concise
"""

# ------------------------------------------------
# AGENT NODE (REASONING ONLY)
# ------------------------------------------------
def agent_node(state: JiraAgentState) -> JiraAgentState:
    messages = state.get("messages", [])

    if not any(isinstance(m, SystemMessage) for m in messages):
        messages = [SystemMessage(content=INCIDENT_SYSTEM_PROMPT)] + messages

    response = llm_with_tools.invoke(messages)
    print('response',response)
    return {"messages": [response]}


# ------------------------------------------------
# TOOL NODE (EXECUTION ONLY)
# ------------------------------------------------
def tool_node(state: JiraAgentState) -> JiraAgentState:
    last_message = state["messages"][-1]
    outputs = []

    for tool_call in last_message.tool_calls:
        tool = TOOLS_BY_NAME[tool_call["name"]]
        try:
            result = tool.invoke(tool_call["args"])
        except Exception as e:
            result = {"error": str(e)}

        outputs.append(
            ToolMessage(
                content=json.dumps(result),
                tool_call_id=tool_call["id"]
            )
        )

    return {"messages": outputs, "result": result}


# ------------------------------------------------
# ROUTER
# ------------------------------------------------
def should_call_tool(state: JiraAgentState):
    last = state["messages"][-1]
    return "tool" if getattr(last, "tool_calls", None) else END


# ------------------------------------------------
# GRAPH
# ------------------------------------------------
graph = StateGraph(JiraAgentState)

graph.add_node("agent", agent_node)
graph.add_node("tool", tool_node)

graph.set_entry_point("agent")

graph.add_conditional_edges(
    "agent",
    should_call_tool,
    {
        "tool": "tool",
        END: END,
    }
)

graph.add_edge("tool", "agent")

memory = InMemorySaver()

jira_agent = graph.compile(checkpointer=memory)

# ------------------------------------------------
# CHAT FUNCTION
# ------------------------------------------------
def chat(user_input: str, thread_id: str):
    result = jira_agent.invoke(
        {
            "messages": [HumanMessage(content=user_input)]
        },
        config={
            "configurable": {
                "thread_id": thread_id
            }
        }
    )
    print("chat result:", result)
    return result["messages"][-1].content



# ------------------------------------------------
# PROJECT BLUEPRINT GENERATION
# ------------------------------------------------
# --- Add these imports to app.py ---
import re
import time

# --- Add this Prompt & Function to app.py ---
PROJECT_BLUEPRINT_PROMPT = """
You are a Jira Program Manager AI. Read the text and produce ONE consolidated JSON object.
IMPORTANT: Return ONLY valid JSON. No explanations or markdown.
Jira Sprint names MUST be under 30 characters.

JSON SCHEMA:
{{
  "project": {{ "key": "PROJ", "name": "Project Name", "description": "Description" }},
  "sprints": [ {{ "name": "Sprint 1" }} ],
  "epics": [
    {{
      "name": "Epic Name",
      "stories": [
        {{ "summary": "Story Summary", "tasks": [ {{ "summary": "Task Summary" }} ] }}
      ]
    }}
  ]
}}

DOCUMENT TEXT:
{chunks}
"""

# def generate_project_blueprint(document_text: str) -> dict:
#     prompt = PROJECT_BLUEPRINT_PROMPT.format(chunks=document_text)
#     response = llm.invoke(prompt)
#     match = re.search(r"\{.*\}", response.content, re.DOTALL)
#     if not match:
#         raise ValueError("No JSON found in LLM output")
#     return json.loads(match.group())
def chunk_text(text: str, max_chars: int = 10000):
    """Splits text into chunks of roughly max_chars."""
    return [text[i:i + max_chars] for i in range(0, len(text), max_chars)]

def generate_project_blueprint(document_text: str) -> dict:
    chunks = chunk_text(document_text)
    all_epics = []
    all_sprints = set() # Use set to avoid duplicate sprint names
    project_info = {"key": "PROJ", "name": "New Project", "description": ""}

    print(f"Processing {len(chunks)} chunks...")

    for i, chunk in enumerate(chunks):
        print(f"Analysing chunk {i+1}/{len(chunks)}...")
        prompt = PROJECT_BLUEPRINT_PROMPT.format(chunks=chunk)
        response = llm.invoke(prompt)
        
        match = re.search(r"\{.*\}", response.content, re.DOTALL)
        if match:
            chunk_json = json.loads(match.group())
            
            # Use project info from the first chunk
            if i == 0:
                project_info = chunk_json.get("project", project_info)
            
            # Collect sprints
            for s in chunk_json.get("sprints", []):
                all_sprints.add(s["name"])
            
            # Collect epics
            all_epics.extend(chunk_json.get("epics", []))

    # Construct the final consolidated blueprint
    consolidated_blueprint = {
        "project": project_info,
        "sprints": [{"name": name} for name in all_sprints],
        "epics": all_epics
    }

    return consolidated_blueprint

# Helper tools for the specific pipeline
def create_managed_project(key: str, name: str, description: str):
    lead_id = jira.myself()["accountId"]
    payload = {
        "key": key, "name": name, "projectTypeKey": "software",
        "projectTemplateKey": "com.pyxis.greenhopper.jira:gh-scrum-template",
        "leadAccountId": lead_id, "description": description, "assigneeType": "PROJECT_LEAD"
    }
    res = jira._session.post(f"{JIRA_URL}/rest/api/3/project", json=payload)
    if not res.ok: raise RuntimeError(res.text)
    return res.json()

def create_managed_sprint(board_id: int, name: str):
    payload = {"name": name[:29], "originBoardId": board_id}
    res = jira._session.post(f"{JIRA_URL}/rest/agile/1.0/sprint", json=payload)
    return res.json()

# ------------------------------------------------
# API
# ------------------------------------------------
@app.route("/jira_chat", methods=["POST"])
def jira_chat():
    data = request.json
    query = data.get("query")
    user_id = data.get("userid", "default")

    output = chat(query, user_id)
    return jsonify({"result": output})


# @app.route("/", methods=["GET"])
# def health():
#     return {"status": "Jira Agent Running"}

@app.route("/")
def index():
    # This renders the index.html from the /templates folder
    return render_template("index.html")

from docx import Document
import io

@app.route("/generate_project", methods=["POST"])
def generate_project():
    # Check if a file was uploaded
    if 'file' not in request.files:
        return jsonify({"error": "No file part"}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400

    try:
        # 1. Extract text from .docx
        f_stream = io.BytesIO(file.read())
        doc = Document(f_stream)
        full_text = []
        for para in doc.paragraphs:
            full_text.append(para.text)
        doc_content = "\n".join(full_text)

        if not doc_content.strip():
            return jsonify({"error": "Document is empty"}), 400

        # 2. LLM generates the blueprint
        print("Generating blueprint...")
        blueprint = generate_project_blueprint(doc_content)
        
        # 3. Create Project
        ts = str(int(time.time()))[-4:]
        p_key = f"{blueprint['project']['key']}{ts}"[:10].upper()
        p_name = f"{blueprint['project']['name']} {ts}"
        
        project = create_managed_project(p_key, p_name, blueprint['project'].get('description', ''))
        
        # 3. Setup Board & Sprints
        time.sleep(2) # Wait for Jira indexing
        boards = jira.boards(projectKeyOrID=p_key)
        board_id = boards[0].id
        
        for s in blueprint.get("sprints", []):
            create_managed_sprint(board_id, s["name"])
            
        # 4. Create Issues
        for epic_data in blueprint.get("epics", []):
            epic = jira.create_issue(project=p_key, summary=epic_data["name"], issuetype={"name": "Epic"})
            for story_data in epic_data.get("stories", []):
                story = jira.create_issue(project=p_key, summary=story_data["summary"], 
                                         issuetype={"name": "Story"}, parent={"key": epic.key})
                for task_data in story_data.get("tasks", []):
                    jira.create_issue(project=p_key, summary=task_data["summary"], 
                                     issuetype={"name": "Sub-task"}, parent={"key": story.key})

        return jsonify({
            "status": "success",
            "project_key": p_key,
            "message": f"Project '{p_name}' successfully created from document."
        })

    except Exception as e:
        print(f"Error: {e}")
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    app.run(debug=True)