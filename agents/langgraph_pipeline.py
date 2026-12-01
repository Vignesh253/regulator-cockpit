# LangGraph 6-Agent Regulatory Compliance Pipeline
import json
from typing import TypedDict, Optional
from langgraph.graph import StateGraph, END

from core.config import call_llm, get_affected_products, supabase
from agents.guardrails import (
    guardrail_check_obligations,
    guardrail_check_severity,
    guardrail_check_conflict_output,
    guardrail_rate_limiter,
)

LLM_CALL_COUNT = {}

# ════════════════════════════════════════════════════════════
# LangGraph Pipeline Definition
# ════════════════════════════════════════════════════════════
class PipelineState(TypedDict):
    product: Optional[dict]
    regulation: dict
    raw_text: str
    obligations: list
    impact_scores: list
    conflicts: list
    resolutions: list
    action_plan: dict
    report_text: str
    severity: str
    jira_key: str
    slack_sent: bool
    guardrail_log: list

def agent_researcher(state: PipelineState) -> PipelineState:
    reg = state["regulation"]
    log = state.get("guardrail_log", [])
    guardrail_rate_limiter("researcher", LLM_CALL_COUNT)
    
    prompt = f"""You are a corporate regulatory compliance research analyst specialising in technology, privacy, hardware manufacturing, and financial regulations.

Regulation: {reg['title']}
Jurisdiction: {reg['jurisdiction']} | Source: {reg['law_name']}

Full text:
{reg['raw_text'][:2500]}

Extract the 4-6 most important COMPLIANCE OBLIGATIONS that would affect companies producing hardware, software, financial products, or services.

Rules for each obligation:
- Start with "Organizations must..." or "Manufacturers must..." or "Companies must..." or "Service providers must..."
- Be specific — include deadlines, percentages, thresholds, technical specifications where mentioned
- Focus on actionable requirements (not context or background)

Return ONLY a numbered list. No preamble."""
    
    result = call_llm("researcher", prompt, max_tokens=600)
    raw_obs = [ln.strip() for ln in result.split("\n") if ln.strip() and ln.strip()[0].isdigit()]
    
    valid_obs, rejected = guardrail_check_obligations(raw_obs)
    if rejected:
        log.append(f"Researcher: rejected {len(rejected)} low-quality obligations")
    
    compliance_topics = ["aml_kyc", "capital_requirements", "data_protection", "lending", "payments", "reporting", "cybersecurity", "hardware_safety", "environmental", "export_control"]
    for ob in valid_obs:
        topic = next((t for t in compliance_topics if any(kw in ob.lower() for kw in [t.replace("_", " "), t])), "compliance")
        try:
            supabase.table("obligations").insert({
                "regulation_id": reg.get("id"),
                "jurisdiction": reg["jurisdiction"],
                "law_name": reg["law_name"],
                "topic": topic,
                "rule_text": ob if isinstance(ob, str) else ob.get("rule_text", ""),
                "severity": "medium",
            }).execute()
        except:
            pass
    
    state["obligations"] = valid_obs
    state["guardrail_log"] = log
    return state

def agent_analyst(state: PipelineState) -> PipelineState:
    guardrail_rate_limiter("analyst", LLM_CALL_COUNT)
    if not state["obligations"]:
        return state
    
    obs_text = "\n".join(ob if isinstance(ob, str) else ob.get("rule_text", "") for ob in state["obligations"])
    prompt = f"""You are a corporate compliance analyst.
Obligations to classify:
{obs_text}

For EACH obligation output one line:
TOPIC | SEVERITY | DEADLINE | REGULATION_TYPE | obligation_text

Where:
- TOPIC: aml_kyc | capital_requirements | data_protection | lending_rules | payment_rules | reporting | consumer_protection | cybersecurity | hardware_safety | environmental | export_control | other
- SEVERITY: low | medium | high | critical
- DEADLINE: immediate | 30_days | 60_days | 72_hours | 6_months | annual | ongoing | unspecified
- REGULATION_TYPE: prudential | conduct | data | operational | financial_crime | safety | manufacturing | environmental

Return ONLY the pipe-separated lines. No headers, no explanation."""
    
    result = call_llm("analyst", prompt, max_tokens=700)
    parsed = []
    for line in result.strip().split("\n"):
        parts = [p.strip() for p in line.split("|")]
        if len(parts) >= 5:
            parsed.append({
                "topic":            parts[0],
                "severity":         parts[1],
                "deadline":         parts[2],
                "regulation_type":  parts[3],
                "rule_text":        "|".join(parts[4:]).strip(),
            })
    state["obligations"] = parsed if parsed else state["obligations"]
    return state

def agent_impact(state: PipelineState) -> PipelineState:
    guardrail_rate_limiter("impact", LLM_CALL_COUNT)
    reg = state["regulation"]
    if state.get("product"):
        products = [state["product"]]
    else:
        products = get_affected_products(reg["jurisdiction"])
    obs_text = "\n".join(ob.get("rule_text", ob) if isinstance(ob, dict) else ob for ob in state["obligations"])
    
    scores = []
    for product in products:
        prompt = f"""You are a corporate compliance risk assessor.
Product: {product['product']} (Category: {product['category']})
Regions: {product['regions']}
Data handled: {product['data_types']}
Owner team: {product['team']}

New obligations from {reg['jurisdiction']} — {reg['law_name']}:
{obs_text[:1000]}

Assess compliance impact:
RISK_SCORE: <1-10>
PRIORITY: <immediate_action|review_needed|monitor|no_action>
GAPS:
- <specific gap 1>
- <specific gap 2>
- <specific gap 3>
ESTIMATED_EFFORT: <days to remediate>
AFFECTED_FEATURES: <comma-separated list of product features/hardware specs/operations impacted>"""
        
        result = call_llm("impact", prompt, max_tokens=400)
        risk_score = 5
        for line in result.split("\n"):
            if line.startswith("RISK_SCORE:"):
                try:
                    risk_score = int(line.split(":")[1].strip().split()[0])
                except:
                    pass
        
        scores.append({
            "product":    product["product"],
            "category":   product["category"],
            "owner":      product["owner"],
            "team":       product["team"],
            "risk_score": risk_score,
            "assessment": result,
        })
    scores.sort(key=lambda x: x["risk_score"], reverse=True)
    state["impact_scores"] = scores
    return state

def agent_conflict_detector(state: PipelineState) -> PipelineState:
    guardrail_rate_limiter("conflict", LLM_CALL_COUNT)
    reg = state["regulation"]
    try:
        other = (
            supabase.table("obligations")
            .select("jurisdiction, law_name, rule_text, topic")
            .neq("jurisdiction", reg["jurisdiction"])
            .limit(15)
            .execute()
        )
        existing_rules = other.data
    except:
        existing_rules = []
    
    if not existing_rules:
        state["conflicts"] = []
        return state
    
    new_text = "\n".join(ob.get("rule_text", ob) if isinstance(ob, dict) else ob for ob in state["obligations"])[:800]
    existing_text = json.dumps(existing_rules, indent=0)[:800]
    
    prompt = f"""You are a cross-jurisdiction corporate compliance conflict specialist.
NEW obligations — {reg['jurisdiction']} / {reg['law_name']}:
{new_text}

EXISTING obligations from other jurisdictions:
{existing_text}

Identify DIRECT CONFLICTS where rules explicitly contradict each other for companies operating across both jurisdictions.

For each conflict:
CONFLICT: <topic name>
JURISDICTIONS: {reg['jurisdiction']} vs <other>
TYPE: <contradiction|stricter_standard|incompatible_deadline|definition_mismatch>
EXPLANATION: <one sentence explaining the exact conflict>
BUSINESS_IMPACT: <one sentence on what this means for product development, manufacturing, or service delivery>

Separate conflicts with a blank line. If no genuine conflicts exist, reply: NO_CONFLICTS"""
    
    result = call_llm("conflict", prompt, max_tokens=600)
    if not guardrail_check_conflict_output(result):
        state["conflicts"] = []
        return state
    
    conflicts = []
    for block in result.strip().split("\n\n"):
        if "CONFLICT:" not in block:
            continue
        lines = {}
        for ln in block.strip().split("\n"):
            if ":" in ln:
                k, v = ln.split(":", 1)
                lines[k.strip()] = v.strip()
        
        conflict = {
            "topic":           lines.get("CONFLICT", "unknown"),
            "jurisdiction_a":  reg["jurisdiction"],
            "jurisdiction_b":  lines.get("JURISDICTIONS", "OTHER").split("vs")[-1].strip(),
            "law_a":           reg["law_name"],
            "law_b":           "Existing regulation",
            "conflict_type":   lines.get("TYPE", "contradiction"),
            "explanation":     lines.get("EXPLANATION", ""),
            "business_impact": lines.get("BUSINESS_IMPACT", ""),
            "severity":        "high",
        }
        try:
            db_res = supabase.table("conflicts").insert({k: v for k, v in conflict.items() if k != "business_impact"}).execute()
            conflict["id"] = db_res.data[0]["id"]
        except:
            conflict["id"] = None
        conflicts.append(conflict)
    
    state["conflicts"] = conflicts
    return state

def agent_resolver(state: PipelineState) -> PipelineState:
    if not state["conflicts"]:
        state["resolutions"] = []
        return state
    
    resolutions = []
    for conflict in state["conflicts"]:
        guardrail_rate_limiter("resolver", LLM_CALL_COUNT)
        prompt = f"""You are a senior regulatory compliance advisor.
Conflict: {conflict['topic']}
Jurisdictions: {conflict['jurisdiction_a']} vs {conflict['jurisdiction_b']}
Type: {conflict['conflict_type']}
Explanation: {conflict['explanation']}
Business impact: {conflict.get('business_impact', 'N/A')}

Provide a detailed resolution path for a global company:
APPROACH: <recommended strategy in one line>
LEGAL_BASIS: <why this approach is defensible>
STEPS:
1. <concrete step with owner role>
2. <concrete step with owner role>
3. <concrete step with owner role>
4. <concrete step with owner role>
EFFORT: <low|medium|high>
TIMELINE: <realistic timeline e.g. 45 days>
INTERIM_CONTROL: <what to do immediately while the full fix is implemented>"""
        
        result = call_llm("resolver", prompt, max_tokens=500)
        resolutions.append({"conflict_topic": conflict["topic"], "resolution_text": result})
        if conflict.get("id"):
            try:
                supabase.table("conflicts").update({"resolution": result}).eq("id", conflict["id"]).execute()
            except:
                pass
    state["resolutions"] = resolutions
    return state

def agent_writer(state: PipelineState) -> PipelineState:
    guardrail_rate_limiter("writer", LLM_CALL_COUNT)
    reg = state["regulation"]
    top_products = state["impact_scores"][:5]
    
    obs_lines = "\n".join(f"- [{ob.get('severity','?').upper()}] [{ob.get('topic','?')}] {ob.get('rule_text', ob) if isinstance(ob, dict) else ob}" for ob in state["obligations"])
    impact_lines = "\n".join(f"- {s['product']} ({s['category']}) | Risk {s['risk_score']}/10 | Owner: {s['owner']}" for s in top_products)
    conflict_lines = "\n".join(f"- {c['topic']}: {c['jurisdiction_a']} vs {c['jurisdiction_b']} [{c['conflict_type']}]" for c in state["conflicts"]) or "None detected"
    
    prompt = f"""You are a Chief Compliance Officer writing an internal compliance action plan for a company.

=== REGULATION ===
Title: {reg['title']}
Jurisdiction: {reg['jurisdiction']}
Law: {reg['law_name']}

=== OBLIGATIONS EXTRACTED ===
{obs_lines[:800]}

=== PRODUCT IMPACT (top 5 by risk) ===
{impact_lines}

=== CONFLICTS ===
{conflict_lines}

Write a structured COMPLIANCE ACTION PLAN with these exact sections:
EXECUTIVE_SUMMARY:
<2-3 sentences covering what changed and why it matters>

TOP_ACTIONS:
1. [OWNER: <team>] [DEADLINE: <X days>] <action>
2. [OWNER: <team>] [DEADLINE: <X days>] <action>
3. [OWNER: <team>] [DEADLINE: <X days>] <action>
4. [OWNER: <team>] [DEADLINE: <X days>] <action>
5. [OWNER: <team>] [DEADLINE: <X days>] <action>

RISK_SUMMARY:
<one sentence on the financial penalty or operational risk if non-compliant>

MONITORING:
<how to track ongoing compliance — metrics, review cadence>

On the very last two lines write:
JIRA_TITLE: [RegulatorAI][{reg['jurisdiction']}] <concise ticket title>
RISK_LEVEL: <LOW|MEDIUM|HIGH|CRITICAL>"""
    
    result = call_llm("writer", prompt, max_tokens=900)
    severity = "MEDIUM"
    jira_title = f"[RegulatorAI][{reg['jurisdiction']}] {reg['law_name'][:50]} Compliance"
    for line in result.split("\n"):
        if line.startswith("RISK_LEVEL:"):
            severity = guardrail_check_severity(line.split(":", 1)[1].strip())
        if line.startswith("JIRA_TITLE:"):
            jira_title = line.split(":", 1)[1].strip()
            
    state["report_text"] = result
    state["severity"] = severity
    state["action_plan"] = {"title": jira_title, "severity": severity, "text": result}
    return state

def build_pipeline():
    g = StateGraph(PipelineState)
    g.add_node("researcher", agent_researcher)
    g.add_node("analyst",    agent_analyst)
    g.add_node("impact",     agent_impact)
    g.add_node("conflict",   agent_conflict_detector)
    g.add_node("resolver",   agent_resolver)
    g.add_node("writer",     agent_writer)
    g.set_entry_point("researcher")
    g.add_edge("researcher", "analyst")
    g.add_edge("analyst",    "impact")
    g.add_edge("impact",     "conflict")
    g.add_edge("conflict",   "resolver")
    g.add_edge("resolver",   "writer")
    g.add_edge("writer",     END)
    return g.compile()

