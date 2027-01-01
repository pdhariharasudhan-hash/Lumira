"""AI Business Studio: the 16 disclosed business methods plus a reserved
slot for the undisclosed Method 17.

Every method produces real, persisted artifacts (exports/reports) built
from the user's brief. Media-dependent steps honestly report provider
availability instead of claiming generation. Approval-gated actions
(publish, send, spend) are recorded but never executed against external
services by this module.
"""
from __future__ import annotations

import csv
import io
import json
import re
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable

from app.services.artifacts.artifact_manager_service import ArtifactManagerService
from app.services.persistence.atomic_json_store import AtomicJsonStore

DISCLOSURE = (
    "AI-assisted draft. Review facts, claims, prices and legal requirements "
    "before use. Lumira never guarantees income or profitability."
)

_METHODS: dict[str, dict[str, Any]] = {
    "website_builder": {
        "title": "AI Website Builder",
        "summary": "Business websites, landing pages, portfolios, product pages, contact forms, SEO metadata and responsive layouts.",
        "approvals": ["publish"],
        "providers": [],
    },
    "ad_creator": {
        "title": "AI Ad Creator",
        "summary": "Ad concepts, scripts, image prompts, storyboards, product descriptions, campaign variations and marketing copy.",
        "approvals": ["publish_campaign", "spend_budget"],
        "providers": ["image_generation", "video_generation"],
    },
    "clipping_studio": {
        "title": "AI Clipping Studio",
        "summary": "Transcript analysis, highlight identification, short-form clip suggestions, captions and export workflows.",
        "approvals": ["publish_clip"],
        "providers": [],
        "note": "Clip suggestions and captions are generated; actual video cutting requires a verified processing engine.",
    },
    "consulting": {
        "title": "AI Consulting Assistant",
        "summary": "Workflow analysis, AI adoption plans, automation opportunities, roadmaps, cost-benefit estimates and client reports.",
        "approvals": ["send_client_report"],
        "providers": [],
    },
    "ghostwriting": {
        "title": "AI Ghostwriting",
        "summary": "Articles, newsletters, social posts, email drafts, video scripts and marketing content in a defined brand voice.",
        "approvals": ["publish_content", "send_messages"],
        "providers": [],
    },
    "dubbing": {
        "title": "AI Dubbing",
        "summary": "Transcription support, translation tables, subtitle (SRT) generation, dubbing workflows and audio export notes.",
        "approvals": ["voice_clone_consent", "publish_media"],
        "providers": ["transcription", "speech_synthesis"],
    },
    "agency": {
        "title": "AI Agency Management",
        "summary": "Client projects, service packages, deliverables, task tracking, campaign planning, approvals and reporting.",
        "approvals": ["client_signoff"],
        "providers": [],
    },
    "voice_agents": {
        "title": "AI Voice Agents",
        "summary": "Inbound call workflows, FAQ handling, appointment requests, summaries, human handoff, call logs and AI disclosure.",
        "approvals": ["telephony_configuration", "publish_agent"],
        "providers": ["telephony"],
    },
    "chatbots": {
        "title": "AI Chatbots",
        "summary": "Website chatbots, support assistants, FAQ bots, knowledge-base assistants and lead qualification bots.",
        "approvals": ["deploy_bot", "contact_customers"],
        "providers": [],
    },
    "lead_gen": {
        "title": "AI Lead Generation",
        "summary": "Business research, prospect qualification, lead organization, outreach drafts and CRM export using lawful sources.",
        "approvals": ["send_outreach", "crm_export_external"],
        "providers": [],
    },
    "automation_builder": {
        "title": "AI Automation Builder",
        "summary": "Workflow triggers, scheduled tasks, data processing, approval checkpoints, error recovery and automation logs.",
        "approvals": ["external_action", "irreversible_action"],
        "providers": [],
    },
    "avatar_creator": {
        "title": "AI Avatar Creator",
        "summary": "Fictional character concepts, avatar designs, biographies, content plans and voice style descriptions.",
        "approvals": ["publish_character"],
        "providers": [],
    },
    "faceless_youtube": {
        "title": "Faceless YouTube Studio",
        "summary": "Channel planning, niche research, scripts, storyboards, narration, thumbnail concepts and production workflows.",
        "approvals": ["publish_video"],
        "providers": ["image_generation", "video_generation", "speech_synthesis"],
    },
    "meme_studio": {
        "title": "AI Meme Page Studio",
        "summary": "Original meme concepts, captions, content calendars, engagement plans and brand-safe content.",
        "approvals": ["publish_content"],
        "providers": ["image_generation"],
    },
    "affiliate": {
        "title": "AI Affiliate Marketing",
        "summary": "Product research, comparison content, review drafts, disclosure templates and campaign tracking.",
        "approvals": ["publish_content", "spend_budget"],
        "providers": [],
    },
    "dropshipping": {
        "title": "AI Dropshipping Assistant",
        "summary": "Product research, store planning, supplier comparison, descriptions, margin calculations and support workflows.",
        "approvals": ["publish_store", "make_purchase"],
        "providers": [],
    },
    "method_17": {
        "title": "Method 17 — Not disclosed",
        "summary": "Reserved slot for an undisclosed business model. No capabilities are implemented or claimed.",
        "approvals": [],
        "providers": [],
        "reserved": True,
    },
}


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:48] or "item"


def _lines(items: list[str]) -> str:
    return "\n".join(f"- {item}" for item in items)


def _md(title: str, brief: str, audience: str, sections: list[tuple[str, str]]) -> str:
    parts = [f"# {title}", "", f"**Audience:** {audience}", "", "## Brief", "", brief, ""]
    for heading, body in sections:
        parts += [f"## {heading}", "", body, ""]
    parts += ["---", "", f"*{DISCLOSURE}*"]
    return "\n".join(parts)


def _deliver(artifacts: ArtifactManagerService, method: str, title: str,
             fmt: str, content: str, source_tag: str) -> dict[str, Any]:
    artifact_type = "reports" if fmt in {"md", "txt"} else "exports"
    artifact = artifacts.create_artifact(artifact_type, content, source_tag, fmt)
    return {"format": fmt, "artifact": artifact}


def _provider_note(names: list[str]) -> str:
    try:
        from app.services.providers.provider_registry import ProviderRegistry
    except Exception:
        return "Provider status could not be checked."
    notes = [
        f"{name}: {'available' if ProviderRegistry.get(name) is not None else 'NOT configured — output limited to text/plans'}"
        for name in names
    ]
    return "; ".join(notes) if notes else "No external media providers required."


# ---------------------------------------------------------------- generators

def _gen_website(brief: str, title: str, audience: str) -> list[dict[str, Any]]:
    slug = _slug(title)
    seo_title = f"{title} — {audience}"[:70]
    description = brief[:155]
    html_doc = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{seo_title}</title>
<meta name="description" content="{description}">
<style>body{{font-family:system-ui,sans-serif;margin:0;color:#17202a;background:#f6f8fb}}header{{padding:3rem 1.2rem;text-align:center;background:#10233f;color:#fff}}main{{max-width:960px;margin:0 auto;padding:2rem 1.2rem}}section{{margin:2rem 0;padding:1.4rem;background:#fff;border-radius:12px;box-shadow:0 1px 4px rgba(0,0,0,.08)}}form label{{display:block;margin:.7rem 0 .2rem}}form input,form textarea{{width:100%;padding:.55rem;box-sizing:border-box}}footer{{text-align:center;padding:2rem;color:#667;font-size:.85rem}}</style>
</head><body>
<header><h1>{title}</h1><p>{brief[:220]}</p></header>
<main>
<section><h2>Overview</h2><p>{brief}</p></section>
<section><h2>Contact</h2><form action="#" method="post"><label>Name<input name="name" required></label><label>Email<input name="email" type="email" required></label><label>Message<textarea name="message" rows="4" required></textarea></label><button type="submit">Send</button></form><p><em>Wire this form to your approved endpoint before publishing.</em></p></section>
</main><footer>Generated by Lumira Business Studio · {slug}</footer>
</body></html>"""
    outline = _md(title, brief, audience, [
        ("Page structure", _lines(["Hero with headline and primary call-to-action", "Value proposition section", "Features / services section", "Social proof or testimonials placeholder", "Contact form", "Footer with legal links"])),
        ("SEO metadata", f"- Title: {seo_title}\n- Description: {description}\n- Canonical slug suggestion: /{slug}\n- Add Open Graph and JSON-LD Organization schema before publishing."),
        ("Responsive notes", "Single-column mobile layout, max-width container on desktop, form fields stack vertically, tap targets ≥44px."),
        ("Publish checklist", _lines(["Replace placeholder claims with verified facts", "Configure form endpoint and spam protection", "Add privacy policy and consent text", "Approve in Lumira before any external publish"])),
    ])
    return [
        {"name": "website.html", "format": "html", "content": html_doc, "artifact_type": "exports"},
        {"name": "website-plan.md", "format": "md", "content": outline, "artifact_type": "reports"},
    ]


def _gen_ads(brief: str, title: str, audience: str) -> list[dict[str, Any]]:
    concepts = [
        {"concept": "Problem-agitate-solve", "hook": f"Tired of {brief[:60]}?", "body": brief[:300], "cta": "Learn more"},
        {"concept": "Before-after", "hook": "See the difference", "body": brief[:300], "cta": "Get started"},
        {"concept": "Social proof", "hook": "Join early customers", "body": brief[:300], "cta": "Sign up"},
    ]
    scripts = []
    for i, c in enumerate(concepts, 1):
        scripts.append(f"### Variant {i} — {c['concept']}\n\n- **Hook (0-3s):** {c['hook']}\n- **Body:** {c['body']}\n- **CTA:** {c['cta']}\n- **Length target:** 15-30s vertical, captions on")
    storyboard = {"title": title, "brief": brief, "scenes": [
        {"scene": i + 1, "visual": c["hook"], "on_screen_text": c["body"][:80], "audio": c["cta"]}
        for i, c in enumerate(concepts)
    ], "status": "concept_storyboard_only"}
    prompts = [f"Editorial ad visual for: {title}. Audience: {audience}. Style: clean product photography, soft studio light, no text overlays." for _ in range(3)]
    copy = _md(title, brief, audience, [
        ("Campaign variations", _lines([f"V{i}: {c['concept']} — {c['hook']} → {c['cta']}" for i, c in enumerate(concepts, 1)])),
        ("Image prompts (for configured image provider)", _lines(prompts)),
        ("Ad scripts", "\n\n".join(scripts)),
        ("Product description draft", f"{title} helps {audience.lower()} with: {brief[:400]}\n\nKey benefit: [state the single strongest verified benefit].\n\n*Do not publish performance claims without evidence.*"),
        ("Provider status", _provider_note(["image_generation", "video_generation"])),
    ])
    return [
        {"name": "ad-concepts.json", "format": "json", "content": json.dumps({"concepts": concepts, "storyboard": storyboard}, indent=2), "artifact_type": "exports"},
        {"name": "ad-campaign.md", "format": "md", "content": copy, "artifact_type": "reports"},
    ]


def _gen_clips(brief: str, title: str, audience: str, transcript: str = "") -> list[dict[str, Any]]:
    source = transcript.strip() or brief
    segments = [s.strip() for s in re.split(r"(?<=[.!?])\s+", source) if len(s.strip()) > 40]
    highlights = []
    for i, seg in enumerate(segments[:12]):
        highlights.append({
            "clip": i + 1,
            "suggested_window": f"{i*15}s–{(i+1)*15+10}s (estimate — align to real timestamps after upload)",
            "hook_line": seg[:110],
            "caption_draft": seg[:90],
            "score_rationale": "opening line + self-contained idea",
        })
    captions = "\n\n".join(f"[{h['clip']}] {h['caption_draft']}" for h in highlights) or "Upload a transcript to generate captions."
    plan = _md(title, brief, audience, [
        ("Transcript analysis", f"{len(segments)} candidate spoken segments detected. Review for hook strength, completeness and brand safety."),
        ("Highlight suggestions", json.dumps(highlights, indent=2)),
        ("Caption drafts", captions),
        ("Export workflow", _lines([
            "Upload source video (processing engine not included in this build)",
            "Attach or paste the transcript, regenerate highlights",
            "Approve each clip window",
            "Export edited clips via a verified video tool — Lumira stores plans and captions only",
        ])),
    ])
    return [
        {"name": "clip-plan.json", "format": "json", "content": json.dumps({"title": title, "highlights": highlights}, indent=2), "artifact_type": "exports"},
        {"name": "clip-captions.md", "format": "md", "content": plan, "artifact_type": "reports"},
    ]


def _gen_consulting(brief: str, title: str, audience: str) -> list[dict[str, Any]]:
    report = _md(title, brief, audience, [
        ("Current-state workflow analysis", f"Describe the client's repeatable workflows touched by: {brief[:300]}\n\nFor each workflow record: trigger, steps, handoffs, time spent, error points, data touched."),
        ("AI adoption opportunities", _lines([
            "Document drafting and summarization where staff re-type known content",
            "First-pass classification of inbound requests with human review",
            "Report generation from structured data",
            "Knowledge-base Q&A with cited sources",
        ])),
        ("Automation roadmap (phases)", _lines([
            "Phase 1 (weeks 1-2): pick one low-risk workflow, define success metric, draft-only AI",
            "Phase 2 (weeks 3-6): add human approval checkpoints and logging",
            "Phase 3 (weeks 7-12): expand to adjacent workflows, measure cost/benefit",
        ])),
        ("Cost-benefit estimate (ESTIMATE — not verified financial results)", "| Item | Estimate | Basis |\n|---|---|---|\n| Staff hours saved | TBD | measure baseline first |\n| Tooling cost | TBD | local-first = near-zero license |\n| Implementation effort | TBD | roadmap above |\n| Risk | Medium | data privacy, over-automation |"),
        ("Client report template", "Executive summary / Findings / Recommended automation opportunities / Phased roadmap / Estimated costs and benefits / Risks and mitigations / Next steps"),
    ])
    return [{"name": "consulting-report.md", "format": "md", "content": report, "artifact_type": "reports"}]


def _gen_ghost(brief: str, title: str, audience: str, voice: str = "") -> list[dict[str, Any]]:
    tone = voice.strip() or "clear, warm, professional"
    pieces = {
        "article": f"# {title}\n\n*Voice: {tone}*\n\n## Introduction\n\n{brief[:400]}\n\n## Key points\n\n1. [Point derived from brief]\n2. [Supporting detail]\n3. [Concrete example or evidence — verify before publishing]\n\n## Conclusion\n\n[Recap and call to action]\n\n*AI-assisted draft — verify all facts and claims.*",
        "newsletter": f"Subject: {title}\n\n{brief[:500]}\n\n---\n\n*You're receiving this because you subscribed. Unsubscribe anytime.*",
        "social_post": f"{title}\n\n{brief[:280]}\n\n#smallbusiness #growth",
        "email_draft": f"Subject: {title}\n\nHi [Name],\n\n{brief[:500]}\n\nBest regards,\n[Your name]\n\n*Draft for review — do not send without approval.*",
        "video_script": f"# {title} — video script\n\nVoice: {tone}\n\n- **Hook (0-5s):** {brief[:120]}\n- **Setup:** context and stakes\n- **Core message:** {brief[:300]}\n- **Proof/ demo:** [insert verified evidence]\n- **CTA:** single clear next step",
    }
    outputs = [{"name": f"ghost-{kind}.md", "format": "md", "content": body, "artifact_type": "reports"} for kind, body in pieces.items()]
    guide = _md(title, brief, audience, [
        ("Brand voice guide", f"Tone: {tone}. Audience: {audience}. Keep claims verifiable; disclose AI assistance where required; never impersonate a real person deceptively."),
        ("Deliverables", _lines(list(pieces))),
    ])
    outputs.append({"name": "brand-voice-guide.md", "format": "md", "content": guide, "artifact_type": "reports"})
    return outputs


def _gen_dubbing(brief: str, title: str, audience: str, transcript: str = "") -> list[dict[str, Any]]:
    segments = [s.strip() for s in re.split(r"(?<=[.!?])\s+", (transcript or brief)) if s.strip()][:40]
    srt_lines = []
    for i, seg in enumerate(segments, 1):
        start = (i - 1) * 4
        srt_lines += [str(i), f"00:00:{start:02d},000 --> 00:00:{start+4:02d},000", seg, ""]
    srt = "\n".join(srt_lines) or "1\n00:00:00,000 --> 00:00:04,000\n[paste transcript segments here]\n"
    workflow = _md(title, brief, audience, [
        ("Dubbing workflow", _lines([
            "1. Source audio → transcript (STT provider or manual transcript)",
            "2. Translate segments (mark each as needs-review; do not auto-publish)",
            "3. Generate SRT subtitles (artifact produced here)",
            "4. Dubbing/TTS via configured speech provider — voice cloning REQUIRES explicit consent",
            "5. Human review → approve → publish",
        ])),
        ("Translation table", "| # | Source segment | Translation (draft) | Review |\n|---|---|---|---|\n" + "\n".join(f"| {i} | {seg[:60]} | [translate] | pending |" for i, seg in enumerate(segments[:10], 1))),
        ("Provider status", _provider_note(["transcription", "speech_synthesis"])),
    ])
    return [
        {"name": "subtitles.srt", "format": "srt", "content": srt, "artifact_type": "exports"},
        {"name": "dubbing-workflow.md", "format": "md", "content": workflow, "artifact_type": "reports"},
    ]


def _gen_agency(brief: str, title: str, audience: str) -> list[dict[str, Any]]:
    board = {
        "client": title, "brief": brief,
        "packages": [
            {"name": "Starter", "deliverables": ["strategy doc", "1 campaign", "30-day calendar"], "price": "TBD"},
            {"name": "Growth", "deliverables": ["everything in Starter", "weekly content", "monthly report"], "price": "TBD"},
            {"name": "Retainer", "deliverables": ["dedicated pod", "priority turnaround", "quarterly review"], "price": "TBD"},
        ],
        "tasks": [{"id": f"t{i}", "title": t, "status": "pending", "owner": None}
                  for i, t in enumerate(["Kickoff call", "Discovery questionnaire", "Strategy draft", "Client review", "Production", "QA", "Delivery", "Retro"], 1)],
        "approval_workflow": ["draft → internal review → client approval → publish/deliver → report"],
    }
    report = _md(title, brief, audience, [
        ("Service packages", json.dumps(board["packages"], indent=2)),
        ("Campaign plan", _lines(["Objective", "Audience", "Channels", "Calendar", "KPIs", "Approval gates"])),
        ("Reporting dashboard data", "Weekly: tasks completed, deliverables shipped, blockers. Monthly: KPI summary + next-month plan."),
    ])
    return [
        {"name": "agency-board.json", "format": "json", "content": json.dumps(board, indent=2), "artifact_type": "exports"},
        {"name": "agency-report.md", "format": "md", "content": report, "artifact_type": "reports"},
    ]


def _gen_voice_agents(brief: str, title: str, audience: str) -> list[dict[str, Any]]:
    faqs = [{"q": f"Question about {brief[:60]}?", "a": "[approved answer]", "confidence": "draft"} for _ in range(5)]
    config = {
        "agent": title, "brief": brief,
        "disclosure_script": "Hello, you are speaking with an automated AI assistant for " + title + ". I can help with common questions or connect you to a human. How can I help?",
        "intents": ["greeting", "faq", "appointment_request", "complaint", "handoff"],
        "appointment_flow": ["collect name", "collect preferred time", "confirm slot", "log request for human confirmation"],
        "handoff_rules": ["explicit request for human", "complaint or legal threat", "low confidence twice", "payment or contract topics"],
        "call_log_fields": ["timestamp", "caller_ref", "intent", "outcome", "transcript_ref", "handoff"],
        "faqs": faqs,
        "provider_status": _provider_note(["telephony"]),
    }
    script = _md(title, brief, audience, [
        ("Inbound call script", config["disclosure_script"] + "\n\nFAQ handling → appointment flow → summary → log."),
        ("Conversation summary template", "Caller intent / Questions asked / Appointment requested (yes/no + details) / Sentiment / Handoff reason / Follow-up owner"),
        ("Deployment note", "Requires a configured telephony provider. No calls are placed or received by this module."),
    ])
    return [
        {"name": "voice-agent.json", "format": "json", "content": json.dumps(config, indent=2), "artifact_type": "exports"},
        {"name": "voice-agent-script.md", "format": "md", "content": script, "artifact_type": "reports"},
    ]


def _gen_chatbots(brief: str, title: str, audience: str) -> list[dict[str, Any]]:
    bot = {
        "name": title, "purpose": brief,
        "personality": "friendly, concise, honest about limits",
        "knowledge_base": [{"topic": t, "answer_draft": "[approved answer]"} for t in ["pricing", "hours", "support", "returns"]],
        "lead_qualification": {"fields": ["need", "timeline", "budget_range"], "score_rule": "qualify if need+timeline present"},
        "escalation": "handoff to human on request, complaint, or two failed answers",
        "disclosure": "Identify as an AI assistant when asked or when required.",
        "embed_snippet": f"<!-- Lumira chatbot: {title} — paste approved snippet on your site -->",
        "test_cases": ["greeting", "pricing question", "complaint escalation", "lead capture", "out-of-scope question"],
    }
    doc = _md(title, brief, audience, [
        ("Bot configuration", json.dumps(bot, indent=2)),
        ("Deployment options", _lines(["Embed snippet on website (requires approved snippet)", "API-backed assistant inside Lumira", "Test script must pass before go-live"])),
    ])
    return [
        {"name": "chatbot-config.json", "format": "json", "content": json.dumps(bot, indent=2), "artifact_type": "exports"},
        {"name": "chatbot-plan.md", "format": "md", "content": doc, "artifact_type": "reports"},
    ]


def _gen_leads(brief: str, title: str, audience: str) -> list[dict[str, Any]]:
    icp = {"ideal_customer": audience or "[define]", "need": brief[:200], "qualification": ["matches ICP", "expressed need", "reachable via lawful channel", "not on suppression list"]}
    headers = ["lead_id", "company", "contact", "source", "need", "status", "last_touch", "notes"]
    rows = [["L-001", "[company]", "[name/email]", "[lawful source]", brief[:60], "new", "", ""]]
    buf = io.StringIO(); csv.writer(buf).writerows([headers] + rows)
    plan = _md(title, brief, audience, [
        ("ICP", json.dumps(icp, indent=2)),
        ("Qualification checklist", _lines(icp["qualification"])),
        ("Outreach draft (requires approval before sending)", f"Subject: Quick question about {brief[:60]}\n\nHi [Name],\n\nI noticed [company] may be working on [need]. We help with [value prop]. Would a 15-minute call be useful?\n\n[Your name]"),
        ("Compliance rules", _lines(["Use only lawful, authorized data sources", "Honor opt-outs and suppression lists", "No bulk unsolicited messaging", "Log consent basis per lead"])),
    ])
    return [
        {"name": "leads.csv", "format": "csv", "content": buf.getvalue(), "artifact_type": "exports"},
        {"name": "lead-gen-plan.md", "format": "md", "content": plan, "artifact_type": "reports"},
    ]


def _gen_automation(brief: str, title: str, audience: str) -> list[dict[str, Any]]:
    flow = {
        "name": title, "trigger": {"type": "manual|schedule|webhook", "detail": brief[:200]},
        "steps": [
            {"step": 1, "action": "collect input", "approval": False},
            {"step": 2, "action": "process/transform data", "approval": False},
            {"step": 3, "action": "approval checkpoint", "approval": True, "approver": "owner"},
            {"step": 4, "action": "external action (send/publish/spend)", "approval": True, "blocked_until_approved": True},
            {"step": 5, "action": "log result", "approval": False},
        ],
        "error_recovery": ["retry once with backoff", "on second failure → notify owner + pause run", "never silently retry external actions"],
        "log_fields": ["run_id", "trigger", "step", "status", "error", "approval", "timestamp"],
    }
    doc = _md(title, brief, audience, [
        ("Workflow definition", json.dumps(flow, indent=2)),
        ("Safety rules", _lines(["External or irreversible actions require explicit approval", "Every run writes an audit log entry", "Failures surface to the owner; nothing is silently retried"])),
    ])
    return [
        {"name": "automation-flow.json", "format": "json", "content": json.dumps(flow, indent=2), "artifact_type": "exports"},
        {"name": "automation-doc.md", "format": "md", "content": doc, "artifact_type": "reports"},
    ]


def _gen_avatar(brief: str, title: str, audience: str) -> list[dict[str, Any]]:
    bible = {
        "name": title, "concept": brief,
        "is_fictional": True,
        "biography": f"{title} is a fictional character created for {audience}. Backstory: {brief[:300]}",
        "visual_direction": "Describe shape language, palette, signature props — original design only",
        "voice_style": "warm, measured, distinct — not an imitation of any real person",
        "content_plan": ["intro post", "behind-the-scenes", "tutorial or story", "community reply"],
        "guardrails": ["Never impersonate a real person without authorization", "Label AI-generated likeness where required", "Keep character consistent across content"],
    }
    doc = _md(title, brief, audience, [("Character bible", json.dumps(bible, indent=2))])
    return [{"name": "avatar-bible.md", "format": "md", "content": doc, "artifact_type": "reports"}]


def _gen_youtube(brief: str, title: str, audience: str) -> list[dict[str, Any]]:
    scripts = []
    for i in range(1, 6):
        scripts.append(f"## Episode {i} script\n\n- Hook: {brief[:100]}\n- Intro: channel premise\n- Body: [verified research points]\n- CTA: subscribe / comment prompt\n- Outro: next episode tease")
    storyboard = {"channel": title, "niche": brief[:200], "episodes": [{"ep": i, "scenes": ["hook", "content", "cta"]} for i in range(1, 6)], "status": "planning_only"}
    thumbs = [f"Thumbnail concept {i}: bold text '{title[:30]}' + high-contrast focal image" for i in range(1, 4)]
    doc = _md(title, brief, audience, [
        ("Channel plan", _lines(["Niche and audience", "Posting cadence", "Series format", "Copyright rules: original or licensed assets only"])),
        ("Video scripts", "\n\n".join(scripts)),
        ("Thumbnail concepts", _lines(thumbs)),
        ("Production workflow", _lines(["Script → storyboard → voiceover (TTS provider if configured) → edit → thumbnail → publish (approval required)"])),
        ("Provider status", _provider_note(["image_generation", "video_generation", "speech_synthesis"])),
    ])
    return [
        {"name": "youtube-plan.json", "format": "json", "content": json.dumps(storyboard, indent=2), "artifact_type": "exports"},
        {"name": "youtube-scripts.md", "format": "md", "content": doc, "artifact_type": "reports"},
    ]


def _gen_memes(brief: str, title: str, audience: str) -> list[dict[str, Any]]:
    concepts = [{"setup": f"When {brief[:60]}", "punchline": "[original caption]", "format": "classic two-panel"} for _ in range(6)]
    calendar_rows = [[f"Day {i}", f"Meme concept {i}", "draft", "pending approval"] for i in range(1, 31)]
    buf = io.StringIO(); csv.writer(buf).writerows([["day", "content", "status", "approval"]] + calendar_rows)
    plan = _md(title, brief, audience, [
        ("Meme concepts", json.dumps(concepts, indent=2)),
        ("Engagement plan", _lines(["Post at audience-active times", "Reply to comments within 2h", "Test 3 formats/week", "Track saves/shares over likes"])),
        ("Brand safety", "No hateful, misleading or copyrighted material; original captions only; disclose brand ownership where required."),
    ])
    return [
        {"name": "meme-concepts.json", "format": "json", "content": json.dumps(concepts, indent=2), "artifact_type": "exports"},
        {"name": "content-calendar.csv", "format": "csv", "content": buf.getvalue(), "artifact_type": "exports"},
        {"name": "meme-plan.md", "format": "md", "content": plan, "artifact_type": "reports"},
    ]


def _gen_affiliate(brief: str, title: str, audience: str) -> list[dict[str, Any]]:
    review = _md(title, brief, audience, [
        ("Comparison table", "| Product | Price | Key feature | Pros | Cons |\n|---|---|---|---|---|\n| [A] | [price] | [feature] | [pros] | [cons] |\n| [B] | [price] | [feature] | [pros] | [cons] |"),
        ("Review draft (placeholders — no fabricated experience)", f"# {title} review\n\n**Disclosure:** I may earn a commission from links on this page.\n\nI tested [product] for [duration]. [YOUR VERIFIED RESULTS GO HERE — do not invent experience.]\n\nPros: [verified]. Cons: [verified].\n\n*This draft contains no fabricated usage claims or earnings.*"),
        ("Campaign tracking", "Track: clicks, conversions, commission per channel. Export monthly CSV."),
    ])
    headers = ["date", "product", "channel", "clicks", "conversions", "commission", "notes"]
    buf = io.StringIO(); csv.writer(buf).writerows([headers, ["", "", "", "0", "0", "0", ""]])
    return [
        {"name": "affiliate-review.md", "format": "md", "content": review, "artifact_type": "reports"},
        {"name": "campaign-tracking.csv", "format": "csv", "content": buf.getvalue(), "artifact_type": "exports"},
    ]


def _gen_dropship(brief: str, title: str, audience: str, cost: float = 0.0, price: float = 0.0) -> list[dict[str, Any]]:
    margin = None
    if cost > 0 and price > 0:
        margin = round((price - cost) / price * 100, 1)
    margin_text = f"**Estimated margin: {margin}%** (price {price} − cost {cost}, before shipping/fees/ads — ESTIMATE)" if margin is not None else "Provide cost and price to compute margin."
    plan = _md(title, brief, audience, [
        ("Product research", f"Niche: {brief[:200]}\n\nCompare: demand signals, competition density, supplier reliability, shipping times, return rates."),
        ("Supplier comparison", "| Supplier | Unit cost | Shipping | MOQ | Rating |\n|---|---|---|---|---|\n| [A] | [cost] | [days] | [qty] | [rating] |"),
        ("Margin calculation", margin_text),
        ("Product description draft", f"{title}: {brief[:300]}\n\n*Fill with verified specs only.*"),
        ("Risk disclosure", _lines([
            "Inventory risk: you may prepay stock that does not sell",
            "Shipping risk: delays and lost parcels hurt reviews",
            "Refund risk: returns and chargebacks reduce margin",
            "Advertising risk: paid traffic may not convert",
            "Legal: comply with consumer protection and platform rules",
        ])),
        ("Approval gates", "No store publication or supplier purchase happens without explicit owner approval in Lumira."),
    ])
    return [{"name": "dropshipping-plan.md", "format": "md", "content": plan, "artifact_type": "reports"}]


_GENERATORS: dict[str, Callable[..., list[dict[str, Any]]]] = {
    "website_builder": lambda b, t, a, **kw: _gen_website(b, t, a),
    "ad_creator": lambda b, t, a, **kw: _gen_ads(b, t, a),
    "clipping_studio": lambda b, t, a, **kw: _gen_clips(b, t, a, kw.get("transcript", "")),
    "consulting": lambda b, t, a, **kw: _gen_consulting(b, t, a),
    "ghostwriting": lambda b, t, a, **kw: _gen_ghost(b, t, a, kw.get("voice", "")),
    "dubbing": lambda b, t, a, **kw: _gen_dubbing(b, t, a, kw.get("transcript", "")),
    "agency": lambda b, t, a, **kw: _gen_agency(b, t, a),
    "voice_agents": lambda b, t, a, **kw: _gen_voice_agents(b, t, a),
    "chatbots": lambda b, t, a, **kw: _gen_chatbots(b, t, a),
    "lead_gen": lambda b, t, a, **kw: _gen_leads(b, t, a),
    "automation_builder": lambda b, t, a, **kw: _gen_automation(b, t, a),
    "avatar_creator": lambda b, t, a, **kw: _gen_avatar(b, t, a),
    "faceless_youtube": lambda b, t, a, **kw: _gen_youtube(b, t, a),
    "meme_studio": lambda b, t, a, **kw: _gen_memes(b, t, a),
    "affiliate": lambda b, t, a, **kw: _gen_affiliate(b, t, a),
    "dropshipping": lambda b, t, a, **kw: _gen_dropship(b, t, a, kw.get("cost", 0.0), kw.get("price", 0.0)),
}


class BusinessStudioService:
    def __init__(self, artifacts: ArtifactManagerService | None = None,
                 store_path: str = "business/business_projects.json"):
        self.artifacts = artifacts or ArtifactManagerService()
        self.store = AtomicJsonStore(Path(store_path))

    # ---------------------------------------------------------- catalogue

    def methods(self) -> list[dict[str, Any]]:
        return [{
            "id": mid,
            "title": meta["title"],
            "summary": meta["summary"],
            "approvals_required": meta["approvals"],
            "providers_needed": meta["providers"],
            "reserved": meta.get("reserved", False),
            "implemented": mid in _GENERATORS,
        } for mid, meta in _METHODS.items()]

    # ---------------------------------------------------------- generation

    def generate(self, method: str, title: str, brief: str,
                 audience: str = "General", extra: dict[str, Any] | None = None) -> dict[str, Any]:
        meta = _METHODS.get(method)
        if meta is None:
            raise ValueError("unknown business method")
        if meta.get("reserved"):
            raise ValueError("method_17 is reserved and not disclosed")
        title = self._clean(title, "title", 160)
        brief = self._clean(brief, "brief", 12000)
        audience = self._clean(audience, "audience", 160)
        extra = extra or {}
        if len(json.dumps(extra)) > 20000:
            raise ValueError("extra payload too large")

        # Safety guards
        lowered = brief.lower()
        if method == "avatar_creator" and ("real person" in lowered or "celebrity" in lowered) and extra.get("authorization_confirmed") is not True:
            raise ValueError("avatar_creator: real-person likeness requires authorization_confirmed=true")
        if method == "ghostwriting" and "impersonate" in lowered and "deceptive" in lowered:
            raise ValueError("ghostwriting: deceptive impersonation is not supported")

        generator = _GENERATORS[method]
        items = generator(brief, title, audience, **extra)
        deliverables = []
        for item in items:
            record = _deliver(self.artifacts, method, title, item["format"], item["content"], f"business_{method}")
            deliverables.append({
                "name": item["name"], "format": item["format"],
                "artifact_id": record["artifact"].get("artifact_id") if isinstance(record["artifact"], dict) else None,
                "artifact": record["artifact"],
                "content": item["content"],
            })
        project_id = uuid.uuid4().hex[:12]
        project = {
            "project_id": project_id,
            "method": method,
            "method_title": meta["title"],
            "title": title,
            "brief": brief,
            "audience": audience,
            "status": "draft",
            "created_at": datetime.now(UTC).isoformat(),
            "deliverables": deliverables,
            "approvals_required": meta["approvals"],
            "approved_actions": [],
            "provider_notes": _provider_note(meta["providers"]) if meta["providers"] else "No external media providers required.",
            "disclosure": DISCLOSURE,
        }
        self._save(project)
        return {"success": True, "project": project}

    # ---------------------------------------------------------- persistence

    def _default(self):
        return {"schema_version": 1, "projects": {}}

    def _save(self, project: dict) -> None:
        def mutate(doc):
            doc.setdefault("projects", {})[project["project_id"]] = project
        self.store.update(mutate, self._default())

    def _load(self, project_id: str) -> dict:
        doc = self.store.read(self._default())
        project = doc.get("projects", {}).get(project_id)
        if not isinstance(project, dict):
            raise KeyError("business project not found")
        return project

    def list_projects(self, limit: int = 50) -> list[dict[str, Any]]:
        doc = self.store.read(self._default())
        projects = list(doc.get("projects", {}).values())
        projects.sort(key=lambda p: p.get("created_at", ""), reverse=True)
        return projects[:limit]

    def get_project(self, project_id: str) -> dict[str, Any]:
        return self._load(project_id)

    def approve(self, project_id: str, action: str, confirmed: bool = False) -> dict[str, Any]:
        project = self._load(project_id)
        if confirmed is not True:
            raise ValueError("approval requires confirmed=true")
        allowed = set(project.get("approvals_required", [])) | {"mark_ready"}
        if action not in allowed:
            raise ValueError(f"action '{action}' is not an approval gate for this project")
        # Approval is recorded only. External publish/send/spend is never
        # executed by this service — it must happen through the owning
        # provider/workflow with its own gates.
        def mutate(doc):
            stored = doc["projects"][project_id]
            stored.setdefault("approved_actions", [])
            if action not in stored["approved_actions"]:
                stored["approved_actions"].append({"action": action, "at": datetime.now(UTC).isoformat()})
            if action == "mark_ready":
                stored["status"] = "approved"
            return stored
        updated = self.store.update(mutate, self._default())
        return {"success": True, "project": updated}

    def export_project(self, project_id: str) -> dict[str, Any]:
        project = self._load(project_id)
        bundle = [f"# {project['title']} — {project['method_title']}", "",
                  f"Status: {project['status']} · Created: {project['created_at']}", "",
                  "## Brief", "", project["brief"], ""]
        for d in project.get("deliverables", []):
            bundle += [f"## Deliverable: {d.get('name')}", ""]
            artifact = d.get("artifact") or {}
            content = d.get("content") or (artifact.get("content") if isinstance(artifact, dict) else None)
            bundle += [str(content) if content else "_(artifact content stored separately)_", ""]
        bundle += ["---", f"*{DISCLOSURE}*"]
        record = self.artifacts.create_artifact("exports", "\n".join(bundle), "business_export", "md")
        return {"success": True, "project_id": project_id, "export": record}

    # ---------------------------------------------------------- evaluator

    def evaluate(self, idea: str) -> dict[str, Any]:
        idea = self._clean(idea, "idea", 2000)
        lowered = idea.lower()
        signals = {
            "existing_demand": self._score_demand(lowered),
            "ai_advantage": self._score_ai(lowered),
            "upfront_risk": self._score_risk(lowered),
        }
        score = (
            {"evidenced": 1, "unclear": 0}[signals["existing_demand"]]
            + {"strong": 2, "moderate": 1}[signals["ai_advantage"]]
            + {"elevated": -1, "low_to_moderate": 0}[signals["upfront_risk"]]
        )
        verdict = "promising" if score >= 3 else "needs_validation"
        return {
            "success": True,
            "idea": idea,
            "triple_check": signals,
            "verdict": verdict,
            "evidence": [
                "Demand signal is inferred from wording only — validate with real customer interviews or search data.",
                "AI advantage is assessed qualitatively; measure actual time/cost after a pilot.",
                "Upfront risk is a heuristic; confirm capital, refund and platform risks separately.",
            ],
            "uncertainty": "high — this is a structured evaluation, not a profitability guarantee.",
            "disclaimer": "Lumira never guarantees income or profitability.",
        }

    @staticmethod
    def _score_demand(text: str) -> str:
        demand_words = ("customers", "demand", "buy", "sell", "market", "audience", "users", "clients")
        return "evidenced" if any(w in text for w in demand_words) else "unclear"

    @staticmethod
    def _score_ai(text: str) -> str:
        ai_words = ("content", "writing", "support", "automation", "chat", "draft", "generate", "repurpose", "translate", "summar")
        return "strong" if sum(1 for w in ai_words if w in text) >= 2 else "moderate"

    @staticmethod
    def _score_risk(text: str) -> str:
        risk_words = ("inventory", "ads", "paid", "supplier", "subscription", "hardware", "stock")
        return "elevated" if any(w in text for w in risk_words) else "low_to_moderate"

    @staticmethod
    def _clean(value: Any, name: str, limit: int) -> str:
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            raise ValueError(f"{name} must contain 1-{limit} characters")
        return value.strip()
