import os
import json
from typing import Optional, Dict, Any, List
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

client = Groq(api_key=os.getenv("GROQ_API_KEY"))

TEMPLATE_LABELS: Dict[str, str] = {
    "legal_notice": "Legal Notice",
    "cheque_bounce_notice": "Section 138 NI Act Demand Notice",
    "civil_plaint": "Civil Plaint / Suit Petition",
    "written_statement": "Written Statement",
    "bail_application": "Bail Application (Section 437/439 CrPC / BNSS)",
    "anticipatory_bail": "Anticipatory Bail Application (Section 438 CrPC / BNSS)",
    "affidavit": "Sworn Affidavit",
    "consumer_complaint": "Consumer Forum Complaint",
    "writ_petition": "Writ Petition (Article 226)",
    "reply_to_notice": "Reply to Legal Notice",
    "vakalatnama_brief": "Case Brief & Synopsis for Filing",
}


def generate_draft(
    case_data: Dict[str, Any],
    template_type: str,
    instructions: Optional[str] = None,
    meeting_notes: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, str]:
    """
    Generate an Indian legal document draft using Groq LLM based on case intake data,
    optional meeting notes context, and custom lawyer instructions.
    """
    template_name = TEMPLATE_LABELS.get(template_type, template_type.replace("_", " ").title())

    entities = case_data.get("additional_entities") or {}
    if isinstance(entities, str):
        try:
            entities = json.loads(entities)
        except Exception:
            entities = {}

    notes_context = ""
    if meeting_notes:
        snippets = []
        for idx, note in enumerate(meeting_notes[:3], start=1):
            summary = note.get("summary") or ""
            actions = note.get("action_items") or []
            decisions = note.get("decisions") or []
            risks = note.get("risk_flags") or []
            snippets.append(
                f"Meeting {idx} Summary: {summary}\n"
                f"Decisions: {json.dumps(decisions, ensure_ascii=False)}\n"
                f"Action Items: {json.dumps(actions, ensure_ascii=False)}\n"
                f"Risk Flags: {json.dumps(risks, ensure_ascii=False)}"
            )
        notes_context = "\n\nRECENT CLIENT MEETING NOTES:\n" + "\n---\n".join(snippets)

    prompt = f"""You are a senior Indian Advocate drafting a formal {template_name}.
Draft a complete, court-ready / formal Indian legal document using the client and case details below.

DOCUMENT TYPE: {template_name}

CLIENT & CASE DETAILS:
- Client Name: {case_data.get('full_name') or 'N/A'}
- Date of Birth: {case_data.get('date_of_birth') or 'N/A'}
- Address: {case_data.get('address') or ''}, {case_data.get('city') or ''}, {case_data.get('state') or ''} - {case_data.get('pin_code') or ''}
- Phone: {case_data.get('phone') or 'N/A'} | Email: {case_data.get('email') or 'N/A'}
- Case Type: {case_data.get('case_type') or 'N/A'}
- Incident Date: {case_data.get('incident_date') or 'N/A'}
- Opposing Party: {case_data.get('opposing_party') or '[OPPOSING PARTY NAME]'}
- Claim Amount / Valuation: {case_data.get('claim_amount') or 'N/A'}
- Preferred Court / Forum: {case_data.get('court_preference') or '[APPROPRIATE COURT / FORUM]'}
- FIR Number: {case_data.get('fir_number') or 'N/A'} | FIR Date: {case_data.get('fir_date') or 'N/A'} | Police Station: {case_data.get('police_station') or 'N/A'}
- Case Description: {case_data.get('case_description') or 'N/A'}
- Extracted Legal Entities: {json.dumps(entities, ensure_ascii=False)}
{notes_context}

ADDITIONAL LAWYER INSTRUCTIONS:
{instructions or 'None provided. Use standard Indian legal drafting format, relevant IPC/BNS/CrPC/BNSS/CPC/NI Act provisions as applicable, prayer clause, and verification/signature block.'}

FORMATTING RULES:
1. Use formal Indian legal drafting style (IN THE COURT OF..., CAUSE TITLE, FACTS OF THE CASE, GROUNDS / LEGAL SUBMISSIONS, PRAYER, VERIFICATION / SIGNATURE BLOCK as appropriate for {template_name}).
2. Wherever a specific detail (like advocate enrollment number, exact court room, or missing date) is not in the case record, use clear bracketed placeholders like [ADVOCATE NAME], [DATE], etc.
3. Return ONLY the drafted legal document text (no markdown code fences or meta-commentary).
"""

    last_error = None
    for model_name in ("openai/gpt-oss-120b", "openai/gpt-oss-20b"):
        try:
            response = client.chat.completions.create(
                model=model_name,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=4096,
            )
            content = response.choices[0].message.content.strip()
            title = f"{template_name} — {case_data.get('full_name') or 'Case #' + str(case_data.get('id', ''))}"
            return {"title": title, "content": content}
        except Exception as e:
            last_error = e
            continue

    raise RuntimeError(f"Groq draft generation failed: {last_error}")
