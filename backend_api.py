# ════════════════════════════════════════════════════════════
# RegulatorAI V2 Cockpit Backend — FastAPI Server
# ════════════════════════════════════════════════════════════

import os
import sys
import time
import json
import re
import hashlib
import traceback
import requests
import feedparser
import asyncio
from datetime import datetime
from typing import TypedDict, List, Dict, Tuple, Optional
from fastapi import FastAPI, HTTPException, Response, Request
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from pydantic import BaseModel
from groq import Groq
from supabase import create_client
from langgraph.graph import StateGraph, END
from jira import JIRA
from fpdf import FPDF
from fpdf.enums import XPos, YPos
from dotenv import load_dotenv

# Load local environment variables from .env file if it exists
load_dotenv()

# Force stdout and stderr to use UTF-8 to prevent encoding errors on Windows terminal
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

app = FastAPI(title="RegulatorAI V2 Cockpit")

# ════════════════════════════════════════════════════════════
# Global exception handler — guarantees every 500 is JSON
# ════════════════════════════════════════════════════════════
# Without this, an unhandled exception anywhere in a route falls through to
# Starlette's default handler, which returns a PLAIN TEXT "Internal Server
# Error" body. The frontend always does `await response.json()` on error
# responses, so that plain-text body causes a confusing secondary error
# ("Unexpected token 'I' ... is not valid JSON") that hides the real cause.
@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    print(f"🔥 Unhandled exception on {request.method} {request.url.path}:")
    traceback.print_exc()
    return JSONResponse(
        status_code=500,
        content={"detail": f"{type(exc).__name__}: {exc}"},
    )


from core.config import (
    GROQ_KEYS, supabase, AGENT_MODELS, FALLBACK_MODEL,
    call_llm, PRODUCT_DB, get_affected_products, search_tavily,
)
from agents.guardrails import (
    guardrail_check_obligations, guardrail_check_severity,
    guardrail_check_conflict_output, guardrail_rate_limiter,
)
from agents.langgraph_pipeline import PipelineState, LLM_CALL_COUNT, build_pipeline
from services.notifications import (
    create_pdf_report, send_slack_rich, create_jira_ticket_rich,
    send_slack_assignment_notification,
)

# ════════════════════════════════════════════════════════════
# FastAPI Pydantic Schemas
# ════════════════════════════════════════════════════════════
class SingleProduct(BaseModel):
    product_name: str
    category: str
    description: str
    data_types: List[str]

class ProductInput(BaseModel):
    products: List[SingleProduct]
    regions: List[str]
    auto_raise_jira: bool
    jira_assignee_name: Optional[str] = None
    jira_assignee_email: Optional[str] = None
    jira_raise_threshold: Optional[int] = 7
    search_live_web: Optional[bool] = False

class ChatPayload(BaseModel):
    message: str
    context_report: str

class JiraManualRaise(BaseModel):
    state: dict
    assignee_name: str
    assignee_email: str
    obligation_text: Optional[str] = None
    topic: Optional[str] = None
    severity: Optional[str] = None

class SchedulerConfigInput(BaseModel):
    enabled: bool
    interval_days: int
    regions: List[str]
    products: List[SingleProduct]
    search_live_web: bool
    auto_raise_jira: bool
    jira_raise_threshold: int
    jira_assignee_name: Optional[str] = None
    jira_assignee_email: Optional[str] = None

# ════════════════════════════════════════════════════════════

# FastAPI Endpoints
# ════════════════════════════════════════════════════════════
@app.get("/", response_class=HTMLResponse)
def get_index():
    return FileResponse("frontend/index.html")

@app.get("/style.css")
def get_style():
    return FileResponse("frontend/style.css", media_type="text/css")

@app.get("/app.js")
def get_app():
    return FileResponse("frontend/app.js", media_type="application/javascript")

@app.get("/static/{filename}")
def get_pdf(filename: str):
    file_path = os.path.join("static", filename)
    if os.path.exists(file_path):
        return FileResponse(file_path, media_type="application/pdf")
    raise HTTPException(status_code=404, detail="PDF report not found")

@app.get("/api/team")
def get_team_members():
    return TEAM_MEMBERS

@app.get("/api/calendar")
def get_calendar_events():
    return CALENDAR_EVENTS

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HISTORY_FILE_PATH = os.path.join(BASE_DIR, "scans_history.json")
SCHEDULER_FILE_PATH = os.path.join(BASE_DIR, "scheduler_config.json")

def load_scheduler_config() -> dict:
    if os.path.exists(SCHEDULER_FILE_PATH):
        try:
            with open(SCHEDULER_FILE_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"⚠️ Error reading scheduler config: {e}")
    return {
        "enabled": False,
        "interval_days": 3,
        "regions": ["US", "EU"],
        "products": [],
        "search_live_web": False,
        "auto_raise_jira": True,
        "jira_raise_threshold": 7,
        "jira_assignee_name": "Vignesh",
        "jira_assignee_email": "vignesh45101@gmail.com",
        "last_run": None
    }

def save_scheduler_config(config: dict):
    try:
        with open(SCHEDULER_FILE_PATH, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2)
    except Exception as e:
        print(f"⚠️ Error saving scheduler config: {e}")


def save_scan_history(input_data: dict, results: dict, overall_severity: str = "LOW", slack_sent: bool = False):
    new_entry = {
        "id": f"scan-{int(time.time())}",
        "timestamp": datetime.now().isoformat(),
        "input_data": input_data,
        "results": results,
        "overall_severity": overall_severity,
        "slack_sent": slack_sent
    }
    
    # Attempt to save to Supabase
    try:
        supabase.table("scans_history").insert(new_entry).execute()
        print("Successfully saved scan history to Supabase.")
    except Exception as e:
        print(f"Failed to save scan history to Supabase: {e}")

    # Fallback/Dual write to local history file
    history = []
    if os.path.exists(HISTORY_FILE_PATH):
        try:
            with open(HISTORY_FILE_PATH, "r", encoding="utf-8") as f:
                history = json.load(f)
        except Exception as e:
            print(f"Error reading history: {e}")
            
    history.insert(0, new_entry)
    try:
        with open(HISTORY_FILE_PATH, "w", encoding="utf-8") as f:
            json.dump(history, f, indent=2)
    except Exception as e:
        print(f"Error saving history to local file: {e}")

@app.get("/api/history")
def get_history():
    # Attempt to fetch from Supabase first
    try:
        res = supabase.table("scans_history").select("*").order("timestamp", desc=True).execute()
        if res.data:
            return res.data
    except Exception as e:
        print(f"Failed to fetch scan history from Supabase: {e}. Falling back to local history file.")

    # Fallback to local history file
    if os.path.exists(HISTORY_FILE_PATH):
        try:
            with open(HISTORY_FILE_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to read local scan history: {e}")
    return []

@app.get("/api/scheduler/config")
def get_scheduler_config():
    return load_scheduler_config()

@app.post("/api/scheduler/config")
def update_scheduler_config(payload: SchedulerConfigInput):
    current = load_scheduler_config()
    current.update({
        "enabled": payload.enabled,
        "interval_days": payload.interval_days,
        "regions": payload.regions,
        "products": [p.dict() for p in payload.products],
        "search_live_web": payload.search_live_web,
        "auto_raise_jira": payload.auto_raise_jira,
        "jira_raise_threshold": payload.jira_raise_threshold,
        "jira_assignee_name": payload.jira_assignee_name,
        "jira_assignee_email": payload.jira_assignee_email
    })
    save_scheduler_config(current)
    return {"status": "success", "config": current}

async def scheduled_scanner_loop():
    print("⏰ [Scheduler] Background loop initialized.")
    while True:
        try:
            config = load_scheduler_config()
            if config.get("enabled"):
                now = datetime.now()
                last_run_str = config.get("last_run")
                last_run = datetime.fromisoformat(last_run_str) if last_run_str else None
                interval_seconds = config.get("interval_days", 3) * 24 * 60 * 60
                
                # Check if it's time to run
                if not last_run or (now - last_run).total_seconds() >= interval_seconds:
                    print(f"⏰ [Scheduler] Running scheduled compliance checks at {now.isoformat()}...")
                    
                    # Construct ProductInput
                    products_list = []
                    for p in config.get("products", []):
                        products_list.append(SingleProduct(
                            product_name=p["product_name"],
                            category=p["category"],
                            description=p["description"],
                            data_types=p["data_types"]
                        ))
                    
                    if products_list:
                        input_data = ProductInput(
                            products=products_list,
                            regions=config.get("regions", []),
                            auto_raise_jira=config.get("auto_raise_jira", True),
                            jira_assignee_name=config.get("jira_assignee_name"),
                            jira_assignee_email=config.get("jira_assignee_email"),
                            jira_raise_threshold=config.get("jira_raise_threshold", 7),
                            search_live_web=config.get("search_live_web", False)
                        )
                        
                        # Run the sync scan flow in an executor to avoid blocking the asyncio event loop
                        loop = asyncio.get_running_loop()
                        scan_results = await loop.run_in_executor(None, run_scan_flow_sync, input_data)
                        
                        print(f"⏰ [Scheduler] Scheduled run complete. Severity: {scan_results.get('overall_severity')}")
                    else:
                        print("⏰ [Scheduler] No products configured for scanning.")
                        
                    config["last_run"] = now.isoformat()
                    save_scheduler_config(config)
        except Exception as e:
            print(f"⚠️ [Scheduler] Error in scheduled scanner loop: {e}")
            
        await asyncio.sleep(60) # check every 60 seconds

@app.on_event("startup")
async def start_scheduler():
    asyncio.create_task(scheduled_scanner_loop())

@app.post("/api/analyze")
def analyze_product(input_data: ProductInput):
    return run_scan_flow_sync(input_data)

def run_scan_flow_sync(input_data: ProductInput):
    results = {}
    overall_severity = "LOW"
    slack_sent = False
    
    # 2. Smart Regulation Selection — matches jurisdiction + category
    REGULATION_BANK = {
        # ── India ──────────────────────────────────────────────
        ("IN", "software"): {
            "id": "mock-dpdp-001",
            "title": "DPDP Act 2023 — Consent & Breach Rules (Data & Software)",
            "jurisdiction": "IN",
            "law_name": "DPDP — India Data Protection Board rules",
            "source_url": "https://meity.gov.in/dpdp",
            "raw_text": (
                "Financial and technology institutions processing personal data must obtain explicit, "
                "informed consent before collection. Data fiduciaries must appoint a "
                "Data Protection Officer. Breach notification to the Data Protection "
                "Board is mandatory within 72 hours. Cross-border transfer of user personal "
                "data is restricted to approved jurisdictions. Penalties for wilful breach "
                "can reach INR 250 crore per incident."
            )
        },
        ("IN", "hardware"): {
            "id": "mock-bis-001",
            "title": "BIS Standards & Telecom Equipment Certification — India Hardware Rules",
            "jurisdiction": "IN",
            "law_name": "Bureau of Indian Standards & DoT TEC Certification",
            "source_url": "https://www.bis.gov.in",
            "raw_text": (
                "All electronic and IT hardware products sold in India must obtain BIS certification "
                "under the Compulsory Registration Scheme (CRS). Telecom equipment requires Mandatory "
                "Testing and Certification of Telecom Equipment (MTCTE) from TEC. IoT devices handling "
                "personal data must comply with DPDP Act 2023 data localization requirements. "
                "Import of electronics requires valid BIS license; non-compliance leads to customs seizure. "
                "Manufacturers must display the ISI mark and ensure products meet IS standards for "
                "electromagnetic compatibility and safety. Violations attract penalties up to INR 10 lakh "
                "per batch and product recall orders."
            )
        },
        ("IN", "payments"): {
            "id": "mock-rbi-pay-001",
            "title": "RBI Payment Aggregator Guidelines & Digital Lending Rules 2024",
            "jurisdiction": "IN",
            "law_name": "RBI — Payment & Settlement Systems Act / Digital Lending Guidelines",
            "source_url": "https://www.rbi.org.in",
            "raw_text": (
                "Payment aggregators must obtain RBI authorization and maintain net worth of INR 25 crore. "
                "All payment data must be stored exclusively in India (data localization mandate). "
                "Regulated entities must disburse and repay loans only through borrower bank accounts. "
                "Key Fact Statement with APR must be provided before loan execution. Customer data "
                "cannot be sold to third parties. Grievance redressal officer must be designated with "
                "30-day resolution SLA. UPI transaction limits and merchant onboarding KYC rules apply."
            )
        },
        ("IN", "lending"): {
            "id": "mock-rbi-lend-001",
            "title": "RBI Digital Lending Guidelines 2024 & Fair Practices Code",
            "jurisdiction": "IN",
            "law_name": "RBI — Digital Lending Regulations",
            "source_url": "https://www.rbi.org.in",
            "raw_text": (
                "Regulated entities must disburse and repay loans only through borrower bank accounts. "
                "All loan servicing must be done by the regulated entity, not third-party apps. "
                "Key Fact Statement (KFS) with APR must be provided before loan execution. "
                "Customer data cannot be sold or shared with third parties without explicit consent. "
                "Grievance redressal officer must be designated with 30-day resolution SLA. "
                "NBFC and fintech lending partners must be disclosed upfront to borrowers. "
                "Cooling-off period for loan cancellation must be provided."
            )
        },
        ("IN", "kyc_aml"): {
            "id": "mock-pmla-001",
            "title": "PMLA & RBI KYC Master Direction — India AML/CFT Rules",
            "jurisdiction": "IN",
            "law_name": "Prevention of Money Laundering Act & RBI KYC Directions",
            "source_url": "https://fiuindia.gov.in",
            "raw_text": (
                "Reporting entities must perform Customer Due Diligence (CDD) using Aadhaar-based "
                "e-KYC or Video KYC as per RBI norms. Suspicious Transaction Reports (STR) must be "
                "filed with FIU-IND within 7 days. Cash transactions above INR 10 lakh must be "
                "reported. Enhanced due diligence required for PEPs and high-risk jurisdictions. "
                "KYC records must be maintained for 5 years after account closure. "
                "Non-compliance attracts penalties under PMLA Section 13 up to INR 5 lakh per default."
            )
        },
        ("IN", "banking"): {
            "id": "mock-rbi-bank-001",
            "title": "RBI Core Banking & IT Governance Framework",
            "jurisdiction": "IN",
            "law_name": "RBI — IT Governance & Cyber Security Framework for Banks",
            "source_url": "https://www.rbi.org.in",
            "raw_text": (
                "Banks must implement a Board-approved IT governance framework. Cyber incidents must "
                "be reported to RBI-CERT within 6 hours. All critical systems require annual VAPT "
                "(Vulnerability Assessment and Penetration Testing). Core banking systems must have "
                "disaster recovery with RTO of 2 hours and RPO of zero. Customer-facing APIs must "
                "implement OAuth 2.0 and data encryption at rest and in transit. Outsourcing of IT "
                "services requires RBI approval and vendor risk assessment."
            )
        },
        # India Materials
        ("IN", "steel"): {
            "id": "mock-steel-in",
            "title": "BIS Steel Quality Control Order (IS 2062)",
            "jurisdiction": "IN",
            "law_name": "Bureau of Indian Standards Steel Quality Mandate",
            "source_url": "https://www.bis.gov.in",
            "raw_text": "All structural and carbon steel items sold in India must conform to IS 2062 specifications. Manufacturers must obtain BIS registration, stamp the ISI logo, and conduct periodic chemical composition testing. Quality certificates detailing carbon equivalent thresholds must be provided with each batch. Heavy penalties apply for selling uncertified structural steel."
        },
        ("IN", "glass"): {
            "id": "mock-glass-in",
            "title": "BIS Flat Glass & Laboratory Glass Safety Standards",
            "jurisdiction": "IN",
            "law_name": "Bureau of Indian Standards Glass Quality Directives",
            "source_url": "https://www.bis.gov.in",
            "raw_text": "Industrial and laboratory glass products in India must meet IS 1385 and IS 3585 parameters. Heavy metal concentrations in coloring pigments must not exceed 0.05% weight. Borosilicate glassware must withstand high-temperature thermal shocks up to 220C. ISI licensing is required for imports."
        },
        ("IN", "plastic"): {
            "id": "mock-plastic-in",
            "title": "India Plastic Waste Management Rules (EPR Registration)",
            "jurisdiction": "IN",
            "law_name": "MoEFCC Plastic Waste Management Amendment Rules 2024",
            "source_url": "https://cpcb.nic.in",
            "raw_text": "All manufacturers and brands using plastic packaging must register with the Central Pollution Control Board (CPCB) for Extended Producer Responsibility (EPR). Use of single-use plastics under 120 microns is banned. Packaging must contain a minimum of 30% recycled polymer content by 2026. Fines up to INR 1 crore apply for missing EPR collection targets."
        },
        ("IN", "wire"): {
            "id": "mock-wire-in",
            "title": "BIS PVC Insulated Electric Cables Standard (IS 694)",
            "jurisdiction": "IN",
            "law_name": "Bureau of Indian Standards Wiring Rules",
            "source_url": "https://www.bis.gov.in",
            "raw_text": "Electric wires and PVC insulated cables up to 1100V must comply with IS 694. Conductors must use high-purity electrolytic copper or aluminum. Thermal tests at 70C and flame-retardant properties are mandatory for building wires. Packaging must state voltage grade and ISI mark details."
        },
        # ── EU ─────────────────────────────────────────────────
        ("EU", "software"): {
            "id": "mock-cra-001",
            "title": "Cyber Resilience Act — Security requirements for digital products",
            "jurisdiction": "EU",
            "law_name": "EU Commission — Cyber Resilience Act (Software/Hardware)",
            "source_url": "https://digital-strategy.ec.europa.eu/en/policies/cyber-resilience-act",
            "raw_text": (
                "Manufacturers of hardware and software with digital elements must ensure "
                "products are designed and developed with cybersecurity in mind. Mandatory "
                "reporting of actively exploited vulnerabilities to ENISA within 24 hours is required. "
                "Security support and updates must be provided for at least 5 years. Products "
                "must bear CE marking to be sold in the EU single market. Non-compliance can lead to "
                "administrative fines up to EUR 15 million or 2.5% of global annual turnover."
            )
        },
        ("EU", "hardware"): {
            "id": "mock-battery-001",
            "title": "EU Battery Regulation & Cyber Resilience Act — Hardware compliance",
            "jurisdiction": "EU",
            "law_name": "EU Commission — Battery passport, CRA, and CE marking",
            "source_url": "https://example.com",
            "raw_text": (
                "Industrial and EV batteries sold in the EU must have a carbon footprint declaration. "
                "A digital Battery Passport is required for all hardware batteries. Minimum levels of "
                "recycled content (cobalt, lithium, nickel) must be met by 2027. Hardware products with "
                "digital elements must comply with the Cyber Resilience Act including mandatory "
                "vulnerability reporting to ENISA within 24 hours and 5-year security update commitment. "
                "CE marking is mandatory. Failure to comply results in product withdrawal and "
                "fines up to EUR 15 million or 2.5% of global annual turnover."
            )
        },
        ("EU", "payments"): {
            "id": "mock-psd2-001",
            "title": "PSD2 & PSD3 — EU Payment Services Directive",
            "jurisdiction": "EU",
            "law_name": "EU — Payment Services Directive (PSD2/PSD3)",
            "source_url": "https://example.com",
            "raw_text": (
                "Payment service providers must implement Strong Customer Authentication (SCA) for "
                "electronic payments. Open Banking APIs must be provided to authorized third-party "
                "providers. Transaction monitoring for fraud detection is mandatory. Customer funds "
                "must be safeguarded in segregated accounts. Incident reporting to national competent "
                "authority required within 4 hours for major operational incidents."
            )
        },
        ("EU", "lending"): {
            "id": "mock-ccd-001",
            "title": "EU Consumer Credit Directive 2023 — Lending transparency rules",
            "jurisdiction": "EU",
            "law_name": "EU — Consumer Credit Directive (CCD)",
            "source_url": "https://example.com",
            "raw_text": (
                "Lenders must provide standardized European Consumer Credit Information (SECCI) "
                "sheets before loan signing. APR calculations must follow EU harmonized methods. "
                "BNPL products above EUR 200 now fall under full CCD regulation. Creditworthiness "
                "assessments are mandatory and must use reliable data sources. Right of withdrawal "
                "within 14 days must be provided. Digital lending platforms must register with "
                "national financial supervisory authorities."
            )
        },
        ("EU", "kyc_aml"): {
            "id": "mock-amld6-001",
            "title": "AMLD6 & EU AML Authority — Anti-Money Laundering Rules",
            "jurisdiction": "EU",
            "law_name": "EU — 6th Anti-Money Laundering Directive (AMLD6)",
            "source_url": "https://example.com",
            "raw_text": (
                "Obliged entities must perform enhanced customer due diligence for transactions above "
                "EUR 10,000. Beneficial ownership registries must be maintained and accessible. "
                "Crypto-asset service providers are now fully within AML scope. STR filing deadline "
                "is 24 hours from detection. EU-wide AML Authority (AMLA) can directly supervise "
                "high-risk cross-border institutions. Penalties up to EUR 5 million or 10% of "
                "annual turnover for non-compliance."
            )
        },
        ("EU", "banking"): {
            "id": "mock-dora-001",
            "title": "DORA — Digital Operational Resilience Act for Financial Entities",
            "jurisdiction": "EU",
            "law_name": "EU — DORA (Digital Operational Resilience Act)",
            "source_url": "https://example.com",
            "raw_text": (
                "Financial entities must implement ICT risk management frameworks reviewed by Board. "
                "Major ICT incidents must be reported to competent authorities within 4 hours. "
                "Annual threat-led penetration testing (TLPT) is mandatory for systemic institutions. "
                "Critical third-party ICT service providers are subject to EU oversight framework. "
                "Business continuity plans must ensure RTO under 2 hours for critical functions."
            )
        },
        # EU Materials
        ("EU", "steel"): {
            "id": "mock-steel-eu",
            "title": "EU Construction Products & Steel Carbon Standards (CBAM)",
            "jurisdiction": "EU",
            "law_name": "EU Construction Products Regulation (EU) 305/2011 & CBAM rules",
            "source_url": "https://ec.europa.eu/growth/sectors/construction/construction-products-regulation-cpr_en",
            "raw_text": "Structural steel items sold in the EU must bear CE marking and conform to EN 10025 standards for mechanical properties. Manufacturers must provide a Declaration of Performance (DoP). Under the Carbon Border Adjustment Mechanism (CBAM), carbon intensity reports must be submitted quarterly starting in 2026. Heavy metal surface coatings (cadmium, lead) are restricted under REACH Annex XVII."
        },
        ("EU", "glass"): {
            "id": "mock-glass-eu",
            "title": "EU Glass Packaging & Borosilicate Standards",
            "jurisdiction": "EU",
            "law_name": "ISO 3585 Properties & REACH Chemical Limits",
            "source_url": "https://echa.europa.eu",
            "raw_text": "Laboratory and chemical glass instruments must meet ISO 3585 specifications for coefficient of mean thermal expansion. Heavy metals (lead, cadmium) in glass colorants must remain under 0.01% by weight. Autoclave pressure rating tags must be permanently etched. Non-compliance leads to recall and market withdrawal."
        },
        ("EU", "plastic"): {
            "id": "mock-plastic-eu",
            "title": "EU Phthalates Restriction & Extended Producer Responsibility",
            "jurisdiction": "EU",
            "law_name": "REACH Annex XVII Phthalate Restrictions & Packaging Directives",
            "source_url": "https://echa.europa.eu",
            "raw_text": "Plastic items and packaging must not contain restricted phthalates (DEHP, DBP, BBP, DIBP) exceeding 0.1% by weight. Material recycling classification codes (SPI codes 1-7) must be embossed on all parts. Manufacturers must participate in Extended Producer Responsibility schemes and register with national registries. Failure leads to fines up to EUR 10 million."
        },
        ("EU", "wire"): {
            "id": "mock-wire-eu",
            "title": "Low Voltage Directive & CE Safety for Wiring",
            "jurisdiction": "EU",
            "law_name": "EU Low Voltage Directive 2014/35/EU",
            "source_url": "https://eur-lex.europa.eu",
            "raw_text": "Manufacturers of electrical wires and cables must ensure insulation materials resist up to 1000V AC or 1500V DC. Copper conductivity must exceed 99.9% IACS. Product packaging must bear CE marking and specify maximum operating temperature limits (e.g. 70C or 90C). Halogen-free low-smoke requirements apply for public installations. Non-compliance results in commercial sales ban and fines up to EUR 500,000."
        },
        # ── US ─────────────────────────────────────────────────
        ("US", "software"): {
            "id": "mock-ccpa-001",
            "title": "CCPA/CPRA — California Consumer Privacy Act & Federal Data Privacy",
            "jurisdiction": "US",
            "law_name": "CCPA/CPRA & proposed American Data Privacy Protection Act",
            "source_url": "https://example.com",
            "raw_text": (
                "Businesses handling personal data of California residents must provide opt-out rights "
                "for data sales. Data breach notification to affected individuals within 72 hours. "
                "Privacy Impact Assessments required for high-risk processing activities. Right to "
                "deletion and data portability must be honored within 45 days. Automated decision-making "
                "systems require disclosure and opt-out mechanisms. Civil penalties up to $7,500 "
                "per intentional violation."
            )
        },
        ("US", "hardware"): {
            "id": "mock-fcc-001",
            "title": "FCC Cyber Trust Mark & IoT Security Requirements",
            "jurisdiction": "US",
            "law_name": "FCC — US Cyber Trust Mark Program & NIST IoT Standards",
            "source_url": "https://example.com",
            "raw_text": (
                "IoT consumer devices must meet NIST cybersecurity criteria to display the US Cyber "
                "Trust Mark. Devices must support unique passwords, regular software updates, and "
                "incident detection. FCC requires RF emission compliance for all wireless hardware. "
                "Connected devices handling health data must comply with HIPAA technical safeguards. "
                "Supply chain security documentation required under Executive Order 14028. "
                "Products failing compliance face market withdrawal and import restrictions."
            )
        },
        ("US", "payments"): {
            "id": "mock-cfpb-001",
            "title": "CFPB Open Banking Rule & Payment Processing Standards",
            "jurisdiction": "US",
            "law_name": "CFPB — Section 1033 Open Banking & PCI DSS",
            "source_url": "https://example.com",
            "raw_text": (
                "Financial institutions must provide consumer-authorized data access via APIs by 2026. "
                "PCI DSS v4.0 compliance mandatory for all entities handling card data. "
                "Real-time payment fraud monitoring and liability frameworks required. "
                "Consumer dispute resolution within 10 business days for electronic fund transfers. "
                "Third-party payment processors must register with FinCEN."
            )
        },
        ("US", "lending"): {
            "id": "mock-tila-001",
            "title": "TILA & ECOA — US Lending Disclosure and Fair Lending Rules",
            "jurisdiction": "US",
            "law_name": "Truth in Lending Act (TILA) & Equal Credit Opportunity Act",
            "source_url": "https://example.com",
            "raw_text": (
                "Lenders must provide Truth in Lending disclosures including APR within 3 business "
                "days of application. Equal Credit Opportunity Act prohibits discrimination in lending. "
                "AI-based underwriting models must be explainable under adverse action notice requirements. "
                "HMDA data reporting required for mortgage-related products. Fair lending audits "
                "must be conducted annually. Penalties up to $1 million per violation."
            )
        },
        ("US", "kyc_aml"): {
            "id": "mock-bsa-001",
            "title": "BSA/AML & FinCEN Corporate Transparency Act",
            "jurisdiction": "US",
            "law_name": "Bank Secrecy Act & Corporate Transparency Act",
            "source_url": "https://example.com",
            "raw_text": (
                "Financial institutions must file SARs within 30 days of detection. CTRs required "
                "for cash transactions over $10,000. Beneficial ownership information must be filed "
                "with FinCEN under the Corporate Transparency Act. Customer Identification Program "
                "(CIP) required for all new accounts. OFAC sanctions screening mandatory for all "
                "transactions. Non-compliance penalties up to $1 million per violation or imprisonment."
            )
        },
        ("US", "banking"): {
            "id": "mock-occ-001",
            "title": "OCC & FFIEC — US Banking Cybersecurity & Operational Resilience",
            "jurisdiction": "US",
            "law_name": "OCC Heightened Standards & FFIEC IT Examination Handbook",
            "source_url": "https://example.com",
            "raw_text": (
                "Banks must implement three lines of defense model for risk management. "
                "Cyber incident notification to OCC required within 36 hours. Annual information "
                "security program assessments required under GLBA Safeguards Rule. Third-party "
                "risk management must follow OCC 2023-17 guidance. Board must receive quarterly "
                "cyber risk reports. Business continuity tests required annually."
            )
        },
        # US Materials
        ("US", "steel"): {
            "id": "mock-steel-us",
            "title": "US ASTM Steel Standards & Buy Clean Act",
            "jurisdiction": "US",
            "law_name": "ASTM Steel Specifications & Buy Clean Policies",
            "source_url": "https://www.astm.org",
            "raw_text": "Structural and carbon steel used in public works must possess ASTM A36 or ASTM A992 certification. Heavy metal content testing (arsenic, lead) is mandatory. Buy Clean policies require the submission of an Environmental Product Declaration (EPD) to verify global warming potential. Violations bar companies from bidding on federal contracts."
        },
        ("US", "glass"): {
            "id": "mock-glass-us",
            "title": "ASTM Glass Specifications & OSHA Safety Labels",
            "jurisdiction": "US",
            "law_name": "ASTM C1048 & OSHA Workplace Hazard Communication",
            "source_url": "https://www.astm.org",
            "raw_text": "Glass components must adhere to ASTM C1048 criteria for heat-treated flat glass. Glazing in hazardous locations must comply with CPSC 16 CFR 1201 standards for impact resilience. Safety compatibility marks must be etched, and heavy metal restrictions of 100ppm cumulative for packing apply under Toxics in Packaging legislation."
        },
        ("US", "plastic"): {
            "id": "mock-plastic-us",
            "title": "US Plastic Recycling Codes & State-level EPR Rules",
            "jurisdiction": "US",
            "law_name": "FTC Green Guides & California SB 54 Plastic Mandates",
            "source_url": "https://www.ftc.gov",
            "raw_text": "Plastic materials must bear standardized SPI resin identification codes. Biodegradable claims must carry ASTM D6400 proof. Under California SB 54 (EPR Act), plastic packaging must achieve a 25% source reduction by 2032. Heavy metal restrictions in dyes must follow state regulations."
        },
        ("US", "wire"): {
            "id": "mock-wire-us",
            "title": "National Electrical Code (NEC) Wiring Standards",
            "jurisdiction": "US",
            "law_name": "NFPA 70 — National Electrical Code & UL certifications",
            "source_url": "https://www.nfpa.org",
            "raw_text": "Electrical wires, wiring devices, and conduits must carry valid UL safety listings (e.g. UL 83 for thermoplastic-insulated wires) and satisfy NEC Article 310 ampacity limits. Copper wiring must satisfy ASTM B3 electrical wire grade. Non-conforming wiring in consumer or building hardware voids insurance liability."
        },
        # ── UK ─────────────────────────────────────────────────
        ("UK", "software"): {
            "id": "mock-ukgdpr-001",
            "title": "UK GDPR & Data Protection Act 2018",
            "jurisdiction": "UK",
            "law_name": "UK GDPR & ICO Enforcement Framework",
            "source_url": "https://ico.org.uk",
            "raw_text": (
                "Organizations processing UK personal data must have a lawful basis for processing. "
                "Data protection impact assessments required for high-risk processing. Breach "
                "notification to ICO within 72 hours. International data transfers require adequacy "
                "decisions or appropriate safeguards. Right to erasure and data portability. "
                "ICO can impose fines up to GBP 17.5 million or 4% of global turnover."
            )
        },
        ("UK", "hardware"): {
            "id": "mock-psti-001",
            "title": "UK PSTI Act 2024 — Product Security and Telecommunications Infrastructure",
            "jurisdiction": "UK",
            "law_name": "UK — Product Security & Telecoms Infrastructure Act",
            "source_url": "https://example.com",
            "raw_text": (
                "Manufacturers must not use default universal passwords on connected devices. "
                "Vulnerability disclosure policy must be published and maintained. Minimum security "
                "update period must be published at point of sale. Compliance statements must be "
                "provided to distributors. Non-compliance penalties up to GBP 10 million or 4% "
                "of qualifying worldwide revenue."
            )
        },
        ("UK", "payments"): {
            "id": "mock-psr-001",
            "title": "UK PSR & FCA Payment Regulations",
            "jurisdiction": "UK",
            "law_name": "UK — Payment Systems Regulator & FCA Conduct Rules",
            "source_url": "https://example.com",
            "raw_text": (
                "Payment firms must comply with FCA Consumer Duty for payment products. "
                "APP fraud reimbursement mandatory for banks and payment firms from Oct 2024. "
                "Open Banking implementation under CMA Order. Operational resilience self-assessment "
                "required annually. Critical payment systems must not exceed 1-hour downtime."
            )
        },
        ("UK", "lending"): {
            "id": "mock-fca-lend-001",
            "title": "FCA Consumer Credit Sourcebook — UK Lending Rules",
            "jurisdiction": "UK",
            "law_name": "FCA — Consumer Credit Sourcebook (CONC)",
            "source_url": "https://example.com",
            "raw_text": (
                "Lenders must conduct affordability assessments before granting credit. BNPL products "
                "to be regulated under FCA from 2025. Interest rate caps apply to high-cost short-term "
                "credit. Persistent debt rules require firms to help customers in difficulty. "
                "Consumer Duty requires firms to deliver good outcomes for borrowers."
            )
        },
        ("UK", "kyc_aml"): {
            "id": "mock-mlr-001",
            "title": "UK Money Laundering Regulations 2017 (as amended)",
            "jurisdiction": "UK",
            "law_name": "UK — MLR 2017 & Sanctions & Anti-Money Laundering Act",
            "source_url": "https://example.com",
            "raw_text": (
                "Firms must conduct customer due diligence and ongoing monitoring. Enhanced due "
                "diligence for PEPs, high-risk countries, and complex transactions. SAR reporting "
                "to NCA within 7 working days. OPBAS oversight for professional body supervisors. "
                "Crypto-asset businesses must register with FCA for AML supervision. "
                "Penalties include unlimited fines and up to 14 years imprisonment."
            )
        },
        ("UK", "banking"): {
            "id": "mock-pra-001",
            "title": "PRA & FCA Operational Resilience — UK Banking Framework",
            "jurisdiction": "UK",
            "law_name": "PRA/FCA — Operational Resilience (SS1/21 & PS21/3)",
            "source_url": "https://example.com",
            "raw_text": (
                "Banks must identify important business services and set impact tolerances. "
                "Scenario testing required to ensure services remain within tolerances. "
                "Third-party critical service providers subject to oversight. Full compliance "
                "with operational resilience requirements by March 2025. Board-level accountability "
                "under Senior Managers & Certification Regime (SM&CR)."
            )
        },
        # UK Materials
        ("UK", "steel"): {
            "id": "mock-steel-uk",
            "title": "UKCA Structural Steel Standards",
            "jurisdiction": "UK",
            "law_name": "BS EN 10025 Steel Requirements & UKCA Mark",
            "source_url": "https://www.bsigroup.com",
            "raw_text": "UK steel manufacturing must satisfy BS EN 10025. All structural steel elements require UKCA marking to be imported or traded within the UK. Chemical testing reports must verify carbon levels are under 0.22%. Non-conforming stock is subject to seizure by trading standards."
        },
        ("UK", "glass"): {
            "id": "mock-glass-uk",
            "title": "UK REACH Chemical Restraints in Glassware",
            "jurisdiction": "UK",
            "law_name": "UK REACH Regulations & British Glass Standards",
            "source_url": "https://www.hse.gov.uk",
            "raw_text": "Borosilicate glass sold in the UK must conform to BS ISO 3585. Pigment chemicals are subject to UK REACH controls, preventing lead levels from exceeding 0.01% weight. Vacuum and autoclavability ratings must be stamped."
        },
        ("UK", "plastic"): {
            "id": "mock-plastic-uk",
            "title": "UK Plastic Packaging Tax & Recycling Audits",
            "jurisdiction": "UK",
            "law_name": "HMRC Plastic Packaging Tax Act 2022",
            "source_url": "https://www.gov.uk",
            "raw_text": "Plastic packaging manufactured in or imported into the UK must contain at least 30% recycled plastic, or pay a tax of GBP 200 per tonne. Detailed records of material recycled content audits must be kept for 6 years. Phthalate limits match the UK REACH limit of 0.1%."
        },
        ("UK", "wire"): {
            "id": "mock-wire-uk",
            "title": "UK Electrical Installations Standard (BS 7671)",
            "jurisdiction": "UK",
            "law_name": "BS 7671:2018+A2:2022 (IET Wiring Regulations)",
            "source_url": "https://electrical.theiet.org",
            "raw_text": "Electrical wiring must comply with the 18th Edition of the IET Wiring Regulations (BS 7671). Copper wire purity must satisfy BS EN 1977. Low-smoke halogen-free (LSHF) sheathing is mandatory in high-occupancy buildings. Fines apply for installing uncertified cables."
        },
        # ── GLOBAL ─────────────────────────────────────────────
        ("GLOBAL", "banking"): {
            "id": "mock-basel3-001",
            "title": "Basel III Finalization — Capital Requirements 2025",
            "jurisdiction": "GLOBAL",
            "law_name": "Basel Committee — Banking Supervision Standards",
            "source_url": "https://example.com",
            "raw_text": (
                "Banks must maintain a minimum Common Equity Tier 1 (CET1) ratio of 4.5%. "
                "The capital conservation buffer requires an additional 2.5% CET1. "
                "Systemically important banks face a GSIB surcharge of 1-3.5%. "
                "Internal models for market risk must be validated annually. "
                "Leverage ratio must remain above 3% of total Tier 1 capital."
            )
        },
        ("GLOBAL", "steel"): {
            "id": "mock-steel-global",
            "title": "ISO Carbon Steel Quality Standard",
            "jurisdiction": "GLOBAL",
            "law_name": "ISO 630 Structural Steels General Specification",
            "source_url": "https://www.iso.org",
            "raw_text": "Structural steel items must meet ISO 630 parameters. Testing for yield strength, tensile strength, and impact energy is required. Environmentally, plants must track Scope 1 and Scope 2 emissions under GHG Protocol guidelines."
        },
        ("GLOBAL", "glass"): {
            "id": "mock-glass-global",
            "title": "ISO 3585 Borosilicate Glass Properties",
            "jurisdiction": "GLOBAL",
            "law_name": "ISO 3585 Borosilicate Glass properties",
            "source_url": "https://www.iso.org",
            "raw_text": "Borosilicate glass 3.3 must demonstrate a linear thermal expansion coefficient of 3.3 x 10^-6 K^-1. Limits on heavy metal extractables are defined. Batch chemical testing must be recorded and traceable."
        },
        ("GLOBAL", "plastic"): {
            "id": "mock-plastic-global",
            "title": "UN Plastic Pollution Treaty & Recycling Coding",
            "jurisdiction": "GLOBAL",
            "law_name": "UN Global Treaty on Plastic Pollution & ISO 1043",
            "source_url": "https://www.unep.org",
            "raw_text": "Plastics must carry ISO 1043 polymer designation symbols. Phthalate plasticizers in child-facing items are globally capped at 0.1%. Extended Producer Responsibility (EPR) mandates tracking plastic waste from lifecycle origin to disposal."
        },
        ("GLOBAL", "wire"): {
            "id": "mock-wire-global",
            "title": "IEC Electrical Cable Safety Standards",
            "jurisdiction": "GLOBAL",
            "law_name": "IEC 60227 PVC Insulated Cables of Rated Voltages",
            "source_url": "https://www.iec.ch",
            "raw_text": "Electrical wiring must satisfy IEC 60227. Continuous voltage resistance, thickness of insulation, and copper core purity must conform. Flame retardancy testing under IEC 60332 is required."
        }
    }

    results = {}
    overall_severity = "LOW"
    slack_sent = False

    pipeline = build_pipeline()

    for prod in input_data.products:
        # 1. Temporarily add the product to PRODUCT_DB so get_affected_products picks it up
        temp_owner = f"{input_data.jira_assignee_name or 'Compliance'} <{input_data.jira_assignee_email or 'compliance@corp.com'}>"
        new_product = {
            "product": prod.product_name,
            "category": prod.category,
            "regions": input_data.regions,
            "data_types": prod.data_types,
            "team": "custom-input-team",
            "owner": temp_owner
        }
        PRODUCT_DB.append(new_product)

        # 2. Smart regulation matching
        selected_regions = input_data.regions
        category = prod.category
        mock_reg = None

        # Try exact match for each selected region
        for region in selected_regions:
            key = (region, category)
            if key in REGULATION_BANK:
                mock_reg = REGULATION_BANK[key]
                break

        # If no exact match, try the first region with any category match
        if not mock_reg:
            for region in selected_regions:
                for cat in [category, "software", "hardware", "payments", "lending", "kyc_aml", "banking", "steel", "glass", "plastic", "wire"]:
                    key = (region, cat)
                    if key in REGULATION_BANK:
                        mock_reg = REGULATION_BANK[key]
                        break
                if mock_reg:
                    break

        # Fallback
        if not mock_reg:
            mock_reg = REGULATION_BANK[("EU", "software")]

        # Live web search override
        if input_data.search_live_web:
            query = f"latest official regulatory compliance obligations rules and directives for {prod.category} ({prod.product_name}) - {prod.description} in {', '.join(input_data.regions)} 2026"
            print(f"  🔍 Performing live Tavily search: '{query}'...")
            tavily_text = search_tavily(query)
            mock_reg = {
                "id": f"live-tavily-{hashlib.md5(tavily_text.encode()).hexdigest()[:8]}",
                "title": f"Live Web Scan: {prod.product_name} in {', '.join(input_data.regions)}",
                "jurisdiction": input_data.regions[0] if input_data.regions else "GLOBAL",
                "law_name": "Tavily Live Search AI Agent Feed",
                "source_url": "https://api.tavily.com",
                "raw_text": tavily_text
            }
        elif prod.description:
            # Inject custom user description to personalize the report context
            mock_reg = mock_reg.copy()
            mock_reg["raw_text"] = f"User Posture/Product Description: {prod.description}\n\nApplicable Regulations:\n{mock_reg['raw_text']}"

        # 3. Build & Run LangGraph Pipeline
        initial_state = {
            "product": new_product,
            "regulation": mock_reg,
            "raw_text": mock_reg["raw_text"],
            "obligations": [],
            "impact_scores": [],
            "conflicts": [],
            "resolutions": [],
            "action_plan": {},
            "report_text": "",
            "severity": "MEDIUM",
            "jira_key": "N/A",
            "slack_sent": False,
            "guardrail_log": []
        }

        try:
            final_state = pipeline.invoke(initial_state)

            target_score_dict = next((s for s in final_state.get("impact_scores", []) if s["product"] == prod.product_name), None)
            target_score = target_score_dict.get("risk_score", 5) if target_score_dict else 5

            # 4. Handle Auto-Jira Ticketing based on score threshold
            jira_key = "N/A"
            if input_data.auto_raise_jira and target_score >= input_data.jira_raise_threshold:
                assignee_query = input_data.jira_assignee_email or input_data.jira_assignee_name
                jira_key = create_jira_ticket_rich(final_state, assignee_query=assignee_query)
                final_state["jira_key"] = jira_key

                # Update workload mapping
                matched_member = next((m for m in TEAM_MEMBERS if (input_data.jira_assignee_name and input_data.jira_assignee_name.lower() in m["name"].lower()) or (input_data.jira_assignee_email and m["email"].lower() == input_data.jira_assignee_email.lower())), None)
                if matched_member:
                    matched_member["active_tasks"] += 1
                    task_title = final_state["action_plan"].get("title", "Compliance Action Plan")
                    matched_member["progress"][task_title] = 10
                    matched_member["status"] = "Busy"
                    CALENDAR_EVENTS.append({
                        "date": "2026-06-25",
                        "title": f"[{prod.product_name}] {task_title}",
                        "assignee": matched_member["name"],
                        "severity": final_state.get("severity", "MEDIUM")
                    })

                # Log in Supabase
                try:
                    conflict_id = final_state["conflicts"][0]["id"] if final_state["conflicts"] else None
                    supabase.table("action_plans").insert({
                        "conflict_id": conflict_id,
                        "title": f"[{prod.product_name}] " + final_state["action_plan"].get("title", "Compliance Plan"),
                        "actions": final_state["obligations"],
                        "owner": input_data.jira_assignee_name or "compliance-team",
                        "deadline": "30 days",
                        "jira_key": jira_key
                    }).execute()
                except Exception as e:
                    print(f"  ⚠️  Action plan DB insert failed: {e}")

            # 5. Send Slack alert
            slack_ok = send_slack_rich(final_state, jira_key)
            final_state["slack_sent"] = slack_ok
            if slack_ok:
                slack_sent = True

            # 6. Generate PDF report
            pdf_path = create_pdf_report(final_state)
            final_state["pdf_report"] = f"/static/{os.path.basename(pdf_path)}"

            # Track overall severity
            p_sev = final_state.get("severity", "MEDIUM").upper()
            if p_sev == "CRITICAL":
                overall_severity = "CRITICAL"
            elif p_sev == "HIGH" and overall_severity != "CRITICAL":
                overall_severity = "HIGH"
            elif p_sev == "MEDIUM" and overall_severity not in ("CRITICAL", "HIGH"):
                overall_severity = "MEDIUM"

            results[prod.product_name] = final_state

        finally:
            if new_product in PRODUCT_DB:
                PRODUCT_DB.remove(new_product)

    # Save to local scan database history
    save_scan_history(input_data.dict(), results, overall_severity, slack_sent)

    return {
        "products": results,
        "overall_severity": overall_severity,
        "slack_sent": slack_sent
    }

@app.post("/api/jira/create")
def manual_create_jira(payload: JiraManualRaise):
    # State mapping
    state = payload.state
    assignee_query = payload.assignee_email or payload.assignee_name
    reg = state.get("regulation", {})
    juris = reg.get("jurisdiction", "GLOBAL")
    
    # Check if this is a specific obligation or the main action plan
    if payload.obligation_text:
        summary = f"[RegulatorAI][{juris}] Obligation: {payload.topic or 'Compliance'}"
        description = f"""h2. Regulatory Obligation Detail
|| Field || Value ||
| *Regulation* | {reg.get('title')} |
| *Jurisdiction* | {juris} |
| *Law / Source* | {reg.get('law_name')} |
| *Topic* | {payload.topic or 'Compliance'} |
| *Severity* | *{payload.severity or 'MEDIUM'}* |

----

h2. Requirement
{payload.obligation_text}

----

h2. Remediation Task
Please verify product implementation against this obligation and document details.
"""
        jira_key = create_jira_ticket_rich(state, assignee_query=assignee_query, summary=summary, description=description)
    else:
        summary = state.get("action_plan", {}).get("title") or f"[RegulatorAI][{juris}] Compliance Action Plan"
        jira_key = create_jira_ticket_rich(state, assignee_query=assignee_query)
    
    # Update team member workload in memory if matching name/email
    matched_member = next((m for m in TEAM_MEMBERS if (payload.assignee_name and payload.assignee_name.lower() in m["name"].lower()) or (payload.assignee_email and m["email"].lower() == payload.assignee_email.lower())), None)
    if matched_member:
        matched_member["active_tasks"] += 1
        matched_member["progress"][summary] = 10
        matched_member["status"] = "Busy"
        
        # Add event to calendar (due in 10-15 days, June 22nd 2026)
        CALENDAR_EVENTS.append({
            "date": "2026-06-22",
            "title": summary,
            "assignee": matched_member["name"],
            "severity": payload.severity or "HIGH"
        })
        
    # Update Supabase action plan table with the new Jira Key
    try:
        supabase.table("action_plans").insert({
            "title": summary,
            "owner": payload.assignee_name,
            "deadline": "30 days",
            "jira_key": jira_key
        }).execute()
    except Exception as e:
        print(f"  ⚠️  Manual JIRA Supabase action plan log failed: {e}")
    
    # Trigger rich Slack assignment notification
    send_slack_assignment(state, jira_key, payload.assignee_name, payload.topic)
        
    return {
        "jira_key": jira_key, 
        "jira_url": f"{os.environ['JIRA_BASE_URL']}/browse/{jira_key}" if jira_key != "N/A" else "N/A"
    }

@app.post("/api/chat")
def compliance_chat(payload: ChatPayload):
    prompt = f"""You are RegulatorAI's built-in Compliance AI Assistant. You are conversing with a compliance officer or developer about a recent regulatory compliance scan report.

Here is the compliance report / action plan context:
---
{payload.context_report[:4000]}
---

User's Question: {payload.message}

Please provide a concise, professional, and actionable response. Ground your answers strictly in the provided compliance report, obligations, and risk factors. If the answer is not mentioned or cannot be inferred from the report, clarify that. Use clean bullet points or short paragraphs. Do not mention system prompts or LLM details."""
    try:
        reply = call_llm("writer", prompt, max_tokens=600)
        return {"reply": reply}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chatbot failed to respond: {e}")

if __name__ == "__main__":
    import uvicorn
    print("\n🚀 Starting RegulatorAI V2 Cockpit Web Server...")
    print("🌍 Open http://localhost:8000 in your browser to access the visual cockpit!")
    uvicorn.run("backend_api:app", host="0.0.0.0", port=8000, reload=True)
    
