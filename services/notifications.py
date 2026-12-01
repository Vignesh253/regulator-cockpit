# Output Generation & External Integrations (PDF, Slack, Jira)
import os
import re
import json
import requests
from datetime import datetime
from typing import Optional
from jira import JIRA
from fpdf import FPDF
from fpdf.enums import XPos, YPos

from agents.langgraph_pipeline import PipelineState

# ════════════════════════════════════════════════════════════
# Output Generation (PDF, Slack, Jira)
# ════════════════════════════════════════════════════════════
def sanitize(text: str) -> str:
    replacements = {
        "\u2014": "-", "\u2013": "-", "\u2018": "'", "\u2019": "'",
        "\u201c": '"', "\u201d": '"', "\u2022": "*", "\u2026": "...",
        "\u00a0": " ", "\u00b0": "deg",
    }
    for ch, rep in replacements.items():
        text = text.replace(ch, rep)
    return text.encode("latin-1", errors="replace").decode("latin-1")

class PDF(FPDF):
    def header(self):
        self.set_font('helvetica', 'B', 12)
        self.cell(0, 10, 'RegulatorAI v2 - Compliance & Regulatory Analysis', border=False, new_x=XPos.LMARGIN, new_y=YPos.NEXT, align='C')
        self.ln(5)
    def footer(self):
        self.set_y(-15)
        self.set_font('helvetica', 'I', 8)
        self.cell(0, 10, f'Page {self.page_no()}', align='C')

def create_pdf_report(state: PipelineState) -> str:
    reg      = state["regulation"]
    severity = state.get("severity", "MEDIUM")
    obs      = state.get("obligations", [])
    impacts  = state.get("impact_scores", [])
    conflicts= state.get("conflicts", [])
    report   = state.get("report_text", "")
    
    pdf = PDF()
    pdf.add_page()
    pdf.set_font("helvetica", "B", 16)
    pdf.cell(0, 10, sanitize(f"Compliance Report: {reg['title'][:50]}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT, align="L")
    pdf.ln(5)
    
    pdf.set_font("helvetica", "B", 10)
    pdf.cell(50, 8, "Jurisdiction", border=1)
    pdf.set_font("helvetica", "", 10)
    pdf.cell(0, 8, sanitize(reg['jurisdiction']), border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.cell(50, 8, "Law / Source", border=1)
    pdf.cell(0, 8, sanitize(reg['law_name']), border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.cell(50, 8, "Risk Level", border=1)
    pdf.cell(0, 8, sanitize(severity), border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(10)
    
    pdf.set_font("helvetica", "B", 12)
    pdf.cell(0, 8, "Executive Summary", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.line(pdf.get_x(), pdf.get_y(), pdf.get_x() + 190, pdf.get_y())
    pdf.ln(3)
    pdf.set_font("helvetica", "", 10)
    
    def extract_section(text, header):
        pattern = rf"{header}:\s*(.*?)(?=\n[A-Z_]+:|$)"
        m = re.search(pattern, text, re.DOTALL | re.IGNORECASE)
        return m.group(1).strip() if m else ""
    
    exec_summary = extract_section(report, "EXECUTIVE_SUMMARY")
    pdf.multi_cell(0, 6, sanitize(exec_summary or report[:300]), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(10)
    
    pdf.set_font("helvetica", "B", 12)
    pdf.cell(0, 8, "Compliance Obligations Extracted", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.line(pdf.get_x(), pdf.get_y(), pdf.get_x() + 190, pdf.get_y())
    pdf.ln(3)
    for i, ob in enumerate(obs):
        pdf.set_font("helvetica", "B", 10)
        topic = ob.get("topic", "compliance") if isinstance(ob, dict) else "compliance"
        sev = ob.get("severity", "medium") if isinstance(ob, dict) else "medium"
        dl = ob.get("deadline", "unspecified") if isinstance(ob, dict) else "unspecified"
        text = ob.get("rule_text", ob) if isinstance(ob, dict) else ob
        pdf.cell(0, 6, sanitize(f"Obligation {i+1} [{topic.upper()}] - Severity: {sev.upper()} | Deadline: {dl}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("helvetica", "", 10)
        pdf.multi_cell(0, 6, sanitize(f"Requirement: {text}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(3)
        
    pdf.ln(5)
    pdf.set_font("helvetica", "B", 12)
    pdf.cell(0, 8, "Product Impact Assessment", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.line(pdf.get_x(), pdf.get_y(), pdf.get_x() + 190, pdf.get_y())
    pdf.ln(3)
    for s in impacts[:5]:
        pdf.set_font("helvetica", "B", 10)
        pdf.cell(0, 6, sanitize(f"Product: {s['product']} | Risk Score: {s['risk_score']}/10"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("helvetica", "", 10)
        pdf.multi_cell(0, 6, sanitize(s['assessment']), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(3)
        
    pdf.ln(5)
    if conflicts:
        pdf.set_font("helvetica", "B", 12)
        pdf.cell(0, 8, "Cross-Jurisdiction Conflicts & Resolutions", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.line(pdf.get_x(), pdf.get_y(), pdf.get_x() + 190, pdf.get_y())
        pdf.ln(3)
        for c in conflicts:
            pdf.set_font("helvetica", "B", 10)
            pdf.cell(0, 6, sanitize(f"Conflict: {c['topic']} ({c['jurisdiction_a']} vs {c['jurisdiction_b']})"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.set_font("helvetica", "", 10)
            pdf.multi_cell(0, 6, sanitize(f"Explanation: {c['explanation']}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            res_text = next((r["resolution_text"] for r in state.get("resolutions", []) if r["conflict_topic"] == c["topic"]), "")
            if res_text:
                pdf.multi_cell(0, 6, sanitize(f"Resolution:\n{res_text}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.ln(3)
            
    pdf.set_font("helvetica", "B", 12)
    pdf.cell(0, 8, "Action Plan Summary", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.line(pdf.get_x(), pdf.get_y(), pdf.get_x() + 190, pdf.get_y())
    pdf.ln(3)
    pdf.set_font("helvetica", "", 10)
    top_actions = extract_section(report, "TOP_ACTIONS")
    pdf.multi_cell(0, 6, sanitize(top_actions or report), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    
    pdf_filename = f"static/compliance_report_{reg['jurisdiction']}_{reg['id'][:8] if 'id' in reg else 'reg'}.pdf"
    os.makedirs("static", exist_ok=True)
    pdf.output(pdf_filename)
    return pdf_filename

def send_slack_rich(state: PipelineState, jira_key: str) -> bool:
    reg      = state["regulation"]
    severity = state.get("severity", "MEDIUM")
    obs      = state.get("obligations", [])
    impacts  = state.get("impact_scores", [])
    conflicts= state.get("conflicts", [])
    
    COLOR = {"LOW": "#36a64f", "MEDIUM": "#f4c542", "HIGH": "#e8721c", "CRITICAL": "#cc0000"}
    ICON  = {"LOW": ":white_check_mark:", "MEDIUM": ":warning:", "HIGH": ":fire:", "CRITICAL": ":rotating_light:"}
    color = COLOR.get(severity, "#aaaaaa")
    icon  = ICON.get(severity, ":bell:")
    jira_url = f"{os.environ['JIRA_BASE_URL']}/browse/{jira_key}" if jira_key != "N/A" else "N/A"
    
    high_risk = [s for s in impacts if s.get("risk_score", 0) >= 6]
    high_risk_text = "\n".join(f"  • *{s['product']}* ({s['category']}) — Risk {s['risk_score']}/10 | Owner: {s['owner']}" for s in high_risk[:4]) or "  _None above threshold_"
    
    top_obs = obs[:3]
    obs_text = "\n".join(f"  {i+1}. {ob.get('rule_text', ob)[:120] if isinstance(ob, dict) else ob[:120]}" for i, ob in enumerate(top_obs))
    
    conflict_text = "\n".join(f"  • [{c['conflict_type']}] {c['topic']}: {c['jurisdiction_a']} vs {c['jurisdiction_b']}" for c in conflicts[:3]) or "  _No conflicts detected_"
    
    payload = {
        "attachments": [{
            "color": color,
            "blocks": [
                {"type": "header", "text": {"type": "plain_text", "text": f"RegulatorAI {icon.replace(':','')} | Compliance Cockpit alert"}},
                {"type": "divider"},
                {
                    "type": "section",
                    "fields": [
                        {"type": "mrkdwn", "text": f"*Regulation:*\n{reg['title'][:80]}"},
                        {"type": "mrkdwn", "text": f"*Jurisdiction:*\n{reg['jurisdiction']}"},
                        {"type": "mrkdwn", "text": f"*Risk Level:*\n{icon} *{severity}*"},
                        {"type": "mrkdwn", "text": f"*Jira Ticket:*\n<{jira_url}|{jira_key}>"},
                    ]
                },
                {"type": "divider"},
                {"type": "section", "text": {"type": "mrkdwn", "text": f"*:office: High-Risk Products (score >= 6/10):*\n{high_risk_text}"}},
                {"type": "section", "text": {"type": "mrkdwn", "text": f"*:clipboard: Top Obligations:*\n{obs_text}"}},
                {"type": "section", "text": {"type": "mrkdwn", "text": f"*:zap: Cross-Jurisdiction Conflicts:*\n{conflict_text}"}},
                {"type": "divider"},
                {"type": "context", "elements": [{"type": "mrkdwn", "text": f"RegulatorAI v2 | {reg['law_name']} | Run: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}"}]}
            ]
        }]
    }
    
    try:
        r = requests.post(os.environ["SLACK_WEBHOOK_URL"], data=json.dumps(payload), headers={"Content-Type": "application/json"}, timeout=5)
        return r.status_code == 200
    except:
        return False

def search_assignee_account_id(jira_client, query: str) -> Optional[str]:
    """Helper to search for an assignee's accountId in Jira Cloud."""
    try:
        users = jira_client.search_users(query=query)
        if users:
            return users[0].accountId
    except Exception as e:
        print(f"  ⚠️  Jira account ID search failed: {e}")
    return None

def create_jira_ticket_rich(state: PipelineState, assignee_query: Optional[str] = None, summary: Optional[str] = None, description: Optional[str] = None) -> str:
    reg      = state["regulation"]
    severity = state.get("severity", "MEDIUM")
    obs      = state.get("obligations", [])
    impacts  = state.get("impact_scores", [])
    conflicts= state.get("conflicts", [])
    report   = state.get("report_text", "")
    action   = state.get("action_plan", {})
    
    priority_map = {"LOW": "Low", "MEDIUM": "Medium", "HIGH": "High", "CRITICAL": "Highest"}
    
    def extract_section(text, header):
        pattern = rf"{header}:\s*(.*?)(?=\n[A-Z_]+:|$)"
        m = re.search(pattern, text, re.DOTALL | re.IGNORECASE)
        return m.group(1).strip() if m else ""
    
    exec_summary  = extract_section(report, "EXECUTIVE_SUMMARY")
    top_actions   = extract_section(report, "TOP_ACTIONS")
    risk_summary  = extract_section(report, "RISK_SUMMARY")
    monitoring    = extract_section(report, "MONITORING")
    
    obs_table = "\n".join(
        f"| {ob.get('topic','?')} | {ob.get('severity','?')} | {ob.get('deadline','?')} | {ob.get('rule_text', ob)[:100] if isinstance(ob, dict) else ob[:100]} |"
        for ob in obs
    ) if obs else "| _None_ | | | |"
    
    impact_table = "\n".join(
        f"| {s['product']} | {s['category']} | {s['risk_score']}/10 | {s['owner']} |"
        for s in impacts[:6]
    ) if impacts else "| _None_ | | | |"
    
    conflict_section = "\n".join(
        f"* *{c['topic']}* — {c['jurisdiction_a']} vs {c['jurisdiction_b']} [{c['conflict_type']}]: {c['explanation']}"
        for c in conflicts
    ) or "_None detected_"
    
    default_description = f"""
h2. Executive Summary
{exec_summary or 'See report text below.'}

----

h2. Regulation Details
|| Field || Value ||
| *Regulation* | {reg['title']} |
| *Jurisdiction* | {reg['jurisdiction']} |
| *Law / Source* | {reg['law_name']} |
| *Risk Level* | *{severity}* |
| *Source URL* | {reg.get('source_url', 'N/A')} |
| *Date Detected* | {datetime.utcnow().strftime('%Y-%m-%d')} |

----

h2. Compliance Obligations Extracted
|| Topic || Severity || Deadline || Obligation ||
{obs_table}

----

h2. Product Impact Assessment (sorted by risk)
|| Product || Category || Risk Score || Owner ||
{impact_table}

----

h2. Cross-Jurisdiction Conflicts
{conflict_section}

----

h2. Action Plan
{top_actions or '_See writer output_'}

----

h2. Risk & Penalty Summary
{risk_summary or 'N/A'}

----

h2. Monitoring & Ongoing Controls
{monitoring or 'N/A'}

----

h2. Acceptance Criteria
* [ ] All HIGH/CRITICAL obligations assigned to owner teams.
* [ ] Product impact risk mitigations implemented.
* [ ] Cross-jurisdiction conflict resolutions reviewed and accepted.
"""

    try:
        jira = JIRA(
            basic_auth=(os.environ["JIRA_EMAIL"], os.environ["JIRA_API_TOKEN"]),
            server=os.environ["JIRA_BASE_URL"],
        )
        issue_dict = {
            'project': {'key': os.environ["JIRA_PROJECT_KEY"]},
            'summary': summary or action.get("title") or f"[RegulatorAI][{reg['jurisdiction']}] Compliance Action Plan",
            'description': description or default_description,
            'issuetype': {'name': 'Task'},
            'priority': {'name': priority_map.get(severity, 'Medium')},
        }
        
        # Search and resolve account ID for assignee if query is provided
        if assignee_query:
            account_id = search_assignee_account_id(jira, assignee_query)
            if account_id:
                issue_dict['assignee'] = {'id': account_id}
                print(f"  👤 Assigning Jira ticket directly to Account ID: {account_id}")
                
        new_issue = jira.create_issue(fields=issue_dict)
        print(f"  ✅ Jira ticket created: {new_issue.key}")
        return new_issue.key
    except Exception as e:
        print(f"  ⚠️  Jira ticket creation failed: {e}")
        return "N/A"

# ════════════════════════════════════════════════════════════
# Team & Calendar Planner In-Memory State
# ════════════════════════════════════════════════════════════
TEAM_MEMBERS = [
    {"username": "viki",  "name": "Vignesh", "email": "vignesh45101@gmail.com", "status": "Available", "active_tasks": 0, "progress": {}},
    {"username": "alice", "name": "Alice",   "email": "alice@corp.com",         "status": "Available", "active_tasks": 0, "progress": {}},
    {"username": "bob",   "name": "Bob",     "email": "bob@corp.com",           "status": "Available", "active_tasks": 0, "progress": {}},
    {"username": "carol", "name": "Carol",   "email": "carol@corp.com",         "status": "Available", "active_tasks": 0, "progress": {}},
]

CALENDAR_EVENTS = []

def send_slack_assignment(state: dict, jira_key: str, assignee_name: str, topic: Optional[str] = None) -> bool:
    reg = state.get("regulation", {})
    jira_url = f"{os.environ['JIRA_BASE_URL']}/browse/{jira_key}" if jira_key != "N/A" else "N/A"
    
    task_desc = f"Obligation Topic: *{topic}*" if topic else "Main Action Plan"
    
    payload = {
        "attachments": [{
            "color": "#06b6d4",
            "blocks": [
                {"type": "header", "text": {"type": "plain_text", "text": "🎫 Compliance Ticket Assigned"}},
                {"type": "divider"},
                {
                    "type": "section",
                    "fields": [
                        {"type": "mrkdwn", "text": f"*Jira Issue:*\n<{jira_url}|{jira_key}>"},
                        {"type": "mrkdwn", "text": f"*Assignee:*\n{assignee_name}"},
                        {"type": "mrkdwn", "text": f"*Task:*\n{task_desc}"},
                        {"type": "mrkdwn", "text": f"*Regulation:*\n{reg.get('title', 'Compliance Policy')}"}
                    ]
                },
                {"type": "divider"},
                {"type": "context", "elements": [{"type": "mrkdwn", "text": f"RegulatorAI v2 | Assignment Update | {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}"}]}
            ]
        }]
    }
    try:
        r = requests.post(os.environ["SLACK_WEBHOOK_URL"], data=json.dumps(payload), headers={"Content-Type": "application/json"}, timeout=5)
        return r.status_code == 200
    except:
        return False

