# Guardrails for agent outputs and per-run rate limiting

# ════════════════════════════════════════════════════════════
# Guardrails
# ════════════════════════════════════════════════════════════
def guardrail_check_obligations(obligations: list) -> tuple[list, list]:
    FILLER_PHRASES = [
        "organizations must comply", "as required by law",
        "follow all applicable", "ensure compliance with all",
        "adhere to regulations", "must follow all rules",
    ]
    valid, rejected = [], []
    for ob in obligations:
        text = ob if isinstance(ob, str) else ob.get("rule_text", "")
        text_lower = text.lower().strip()
        if len(text_lower) < 25:
            rejected.append(ob)
        elif any(text_lower.startswith(f) for f in FILLER_PHRASES):
            rejected.append(ob)
        else:
            valid.append(ob)
    return valid, rejected

def guardrail_check_severity(severity: str) -> str:
    valid = {"LOW", "MEDIUM", "HIGH", "CRITICAL"}
    s = severity.strip().upper()
    return s if s in valid else "MEDIUM"

def guardrail_check_conflict_output(raw: str) -> bool:
    if not raw or len(raw.strip()) < 10:
        return False
    if raw.strip().upper() in ("NO_CONFLICTS", "NONE", "N/A"):
        return False
    return True

def guardrail_rate_limiter(agent: str, call_count: dict, max_per_run: int = 20):
    call_count[agent] = call_count.get(agent, 0) + 1
    if call_count[agent] > max_per_run:
        raise Exception(f"GUARDRAIL: Agent '{agent}' exceeded {max_per_run} calls")

