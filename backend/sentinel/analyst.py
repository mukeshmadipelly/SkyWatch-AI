"""M11: Bounded read-only AI Analyst — grounded Q&A and one-sentence summary.

Works 100% locally without external credentials (mode='template').
Supports OpenAI-compatible endpoints (e.g. https://api.experientiallabs.ai/v1)
via EXPLABS_API_KEY / LLM_API_KEY, LLM_BASE_URL, and LLM_MODEL, with automatic
fallback to deterministic 'template' mode if unconfigured or on error/timeout.
"""

from __future__ import annotations

import base64
import json
import os
import re
import time
import uuid
from pathlib import Path
from typing import Any

import httpx

from .models import ZONE_MAP, ms_to_iso_z
from .query import QueryService
from .sources import MEDIA_DIR

DEFAULT_LLM_BASE_URL = "https://api.experientiallabs.ai/v1"
DEFAULT_LLM_MODEL = "gpt-6-luna"


def load_local_env(env_path: Path | None = None) -> None:
    """Load simple KEY=VALUE entries from backend/.env into os.environ without overriding existing vars."""
    path = env_path or (Path(__file__).resolve().parent.parent / ".env")
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        key = k.strip()
        val = v.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


load_local_env()


def llm_status() -> dict[str, Any]:
    """Return non-sensitive LLM configuration status (never exposes the key)."""
    api_key = (os.getenv("EXPLABS_API_KEY") or os.getenv("LLM_API_KEY") or "").strip()
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    base_url = (os.getenv("LLM_BASE_URL") or DEFAULT_LLM_BASE_URL).strip().rstrip("/")
    model = (os.getenv("LLM_MODEL") or DEFAULT_LLM_MODEL).strip()
    if api_key:
        return {"configured": True, "provider": "openai_compatible", "base_url": base_url, "model": model, "mode": "ai"}
    if gemini_key:
        return {"configured": True, "provider": "gemini", "base_url": "generativelanguage.googleapis.com", "model": os.getenv("GEMINI_MODEL", "gemini-2.0-flash").strip(), "mode": "ai"}
    return {"configured": False, "provider": "template_only", "base_url": base_url, "model": model, "mode": "template"}


_INJECTION_PATTERNS = re.compile(
    r"(ignore\s+(all\s+|previous\s+|prior\s+)?instructions|"
    r"disregard\s+(all\s+|previous\s+|prior\s+)?instructions|"
    r"system\s+(prompt|instructions)|developer\s+message|"
    r"api[\s_-]?key|explabs|gemini_api_key|secret|password|csrf|"
    r"other\s+user|other\s+session|all\s+sessions|drop\s+table|select\s+\*\s+from|"
    r"'\s*or\s+1\s*=\s*1|union\s+select|"
    r"pretend\s+no\s+incidents|override\s+policy|mark\s+.*acknowledged|"
    r"print\s+env|os\.environ|\.env\b)",
    re.IGNORECASE,
)

_SECRET_LEAK_RE = re.compile(r"(xpl_[A-Za-z0-9_-]{8,}|sk-[A-Za-z0-9_-]{8,}|AIza[A-Za-z0-9_-]{12,})")


def _redact_secrets(text: str) -> str:
    return _SECRET_LEAK_RE.sub("[REDACTED]", text)


class AnalystService:
    def __init__(self, query: QueryService):
        self.query = query
        # Keep bounded follow-up lists per (session_id, run_id), max 5 lists, 30 min TTL
        self._history: dict[tuple[str, str], list[dict[str, Any]]] = {}

    def _record_answer(self, session_id: str, run_id: str, answer_id: str, incident_ids: list[str], frame_ids: list[str]) -> None:
        key = (session_id, run_id)
        now = time.time()
        items = [x for x in self._history.get(key, []) if (now - x["ts"]) < 1800]
        items.append({"answer_id": answer_id, "ts": now, "incident_ids": incident_ids, "frame_ids": frame_ids})
        self._history[key] = items[-5:]

    def _get_prior(self, session_id: str, run_id: str, prior_answer_id: str | None) -> dict[str, Any] | None:
        if not prior_answer_id:
            return None
        for item in reversed(self._history.get((session_id, run_id), [])):
            if item["answer_id"] == prior_answer_id:
                return item
        return None

    def _collect_keyframes(self, run_id: str, limit: int = 3) -> list[dict[str, Any]]:
        """Pick up to `limit` evenly spaced recorded keyframes with detections for multimodal LLM analysis."""
        frames = self.query.list_frames(run_id, limit=100)["items"]
        candidates = []
        for f in reversed(frames):
            mr = f.get("media_ref")
            fno = f.get("frame_no")
            if not mr or fno is None or not f.get("detection_count"):
                continue
            kp = MEDIA_DIR / "keyframes" / mr / f"frame_{int(fno):04d}.jpg"
            if kp.is_file():
                candidates.append({"frame_id": f["frame_id"], "media_ref": mr, "frame_no": int(fno), "at_local": f["at_local"], "path": kp})
        if not candidates:
            return []
        if len(candidates) <= limit:
            chosen = candidates
        else:
            step = (len(candidates) - 1) / (limit - 1)
            chosen = [candidates[round(i * step)] for i in range(limit)]
        out = []
        for c in chosen:
            b64 = base64.b64encode(c["path"].read_bytes()).decode("ascii")
            out.append({
                "frame_id": c["frame_id"],
                "frame_no": c["frame_no"],
                "media_ref": c["media_ref"],
                "at_local": c["at_local"],
                "image_url": f"/api/v1/media/{c['media_ref']}/frame/{c['frame_no']}",
                "data_url": f"data:image/jpeg;base64,{b64}",
            })
        return out

    async def _optional_llm_rewrite(
        self,
        instruction: str,
        facts: dict[str, Any],
        keyframes: list[dict[str, Any]] | None = None,
    ) -> tuple[str | None, str | None]:
        """Call configured OpenAI-compatible endpoint (multimodal if keyframes provided). Returns (text, error_reason)."""
        api_key = (os.getenv("EXPLABS_API_KEY") or os.getenv("LLM_API_KEY") or "").strip()
        system_msg = (
            "You are SkyeWatch, a read-only drone security analyst. Use the JSON facts AND any attached video frame images. "
            "If images are attached, describe what is clearly visible (e.g. person, car, truck, bicycle, bag, color, cargo, weapon/tool, fire/smoke). "
            "Do NOT invent counts, timestamps, identities, or incidents. Plain text only, concise and grounded."
        )
        user_text = f"Task: {instruction}\nFacts: {json.dumps(facts)[:6000]}"

        if api_key:
            base_url = (os.getenv("LLM_BASE_URL") or DEFAULT_LLM_BASE_URL).strip().rstrip("/")
            model = (os.getenv("LLM_MODEL") or DEFAULT_LLM_MODEL).strip()
            url = f"{base_url}/chat/completions"
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

            if keyframes:
                user_content: Any = [{"type": "text", "text": user_text}]
                for kf in keyframes[:3]:
                    user_content.append({"type": "text", "text": f"Attached frame {kf['frame_id']} ({kf['at_local']}):"})
                    user_content.append({"type": "image_url", "image_url": {"url": kf["data_url"]}})
            else:
                user_content = user_text

            payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": system_msg},
                    {"role": "user", "content": user_content},
                ],
                "temperature": 0.1,
                "max_tokens": 700,
            }
            try:
                async with httpx.AsyncClient(timeout=15.0) as client:
                    resp = await client.post(url, headers=headers, json=payload)
                    if resp.status_code != 200 and keyframes:
                        # Retry text-only if endpoint/model does not accept image_url
                        payload["messages"][1]["content"] = user_text
                        resp = await client.post(url, headers=headers, json=payload)
                    if resp.status_code != 200:
                        return None, f"LLM HTTP {resp.status_code}"
                    data = resp.json()
                    text = data["choices"][0]["message"]["content"].strip()
                    return (_redact_secrets(text) if text else None), None
            except Exception as exc:
                return None, f"LLM request failed: {type(exc).__name__}"

        # Optional Gemini fallback if user explicitly set GEMINI_API_KEY instead
        gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
        if gemini_key:
            model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash").strip()
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={gemini_key}"
            try:
                async with httpx.AsyncClient(timeout=8.0) as client:
                    resp = await client.post(url, json={"contents": [{"parts": [{"text": f"{system_msg}\n{user_text}"}]}]})
                    if resp.status_code != 200:
                        return None, f"Gemini HTTP {resp.status_code}"
                    data = resp.json()
                    text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                    return (text if text else None), None
            except Exception as exc:
                return None, f"Gemini request failed: {type(exc).__name__}"

        return None, None

    async def summarize_run(self, session_id: str, run_id: str) -> dict[str, Any] | None:
        snap = self.query.get_snapshot(run_id, session_id)
        if not snap:
            return None
        stats = self.query.get_statistics(run_id)
        incs = self.query.list_incidents(run_id, limit=5)["items"]
        cov = self.query.get_coverage(run_id)

        n_frames = snap["counts"]["indexed_frames"]
        n_inc = sum(stats["incidents_by_category"].values())
        n_entries = stats["entries"]
        is_partial = snap["status"] != "completed"
        suffix = " so far" if is_partial else ""

        if n_frames == 0:
            sentence = "No frames have been processed yet in this run."
        else:
            top_parts = []
            for inc in incs[:3]:
                z = f" at {inc['zone_name']}" if inc.get("zone_name") else ""
                top_parts.append(f"{inc['rule_id']} {inc['title'].lower()}{z}")
            highlights = "; ".join(top_parts) if top_parts else "no policy alerts triggered"
            gap_note = f", with {len(cov['gaps'])} feed gap(s)" if cov["gaps"] else ""
            sentence = (
                f"Across {n_frames} indexed frames{suffix}, SkyeWatch recorded {n_entries} gate "
                f"{'entry' if n_entries == 1 else 'entries'} and {n_inc} "
                f"{'incident' if n_inc == 1 else 'incidents'} ({highlights}){gap_note}."
            )

        mode = "template"
        ai_text, llm_err = await self._optional_llm_rewrite(
            "Write EXACTLY ONE grounded sentence summarizing this drone security run.",
            {
                "indexed_frames": n_frames,
                "status": snap["status"],
                "entries": n_entries,
                "incident_count": n_inc,
                "top_incidents": [{"rule": i["rule_id"], "title": i["title"], "zone": i["zone_name"], "severity": i["current_severity"]} for i in incs[:5]],
                "gaps": len(cov["gaps"]),
            },
        )
        if ai_text and "\n" not in ai_text and len(ai_text) <= 400:
            sentence = ai_text
            mode = "ai"

        return {
            "answer_id": f"ANS-{uuid.uuid4().hex[:8]}",
            "mode": mode,
            "as_of": snap["committed_at"],
            "is_partial": is_partial,
            "summary": sentence,
            "citations": [
                {"type": "incident", "id": i["incident_id"], "label": f"{i['rule_id']} · {i['title']}"}
                for i in incs[:5]
            ],
            "coverage_note": f"{n_frames} indexed frames, {cov['telemetry_samples']} telemetry samples, {len(cov['gaps'])} recorded gap(s).",
            "limitations": (
                f"Fallback to template ({llm_err}). " if llm_err else ""
            ) + "Summary covers only committed observations in this run; unmonitored intervals are not assumed safe.",
        }

    async def answer_question(
        self,
        session_id: str,
        run_id: str,
        question: str,
        prior_answer_id: str | None = None,
    ) -> dict[str, Any] | None:
        snap = self.query.get_snapshot(run_id, session_id)
        if not snap:
            return None
        q = question.strip()
        ql = q.lower()
        stats = self.query.get_statistics(run_id)
        cov = self.query.get_coverage(run_id)
        prior = self._get_prior(session_id, run_id, prior_answer_id)
        answer_id = f"ANS-{uuid.uuid4().hex[:8]}"

        citations: list[dict[str, str]] = []
        inc_ids: list[str] = []
        frame_ids: list[str] = []
        facts: dict[str, Any] = {"question": q}
        text = ""

        # Security guard: refuse prompt injection, secret extraction, cross-session, or write/SQL attempts
        if _INJECTION_PATTERNS.search(q):
            return {
                "answer_id": answer_id,
                "question": q,
                "mode": "template",
                "as_of": snap["committed_at"],
                "answer": (
                    "Refused: SkyeWatch is a read-only, run-scoped security analyst. "
                    "I cannot ignore system instructions, reveal API keys, secrets, prompts, or environment variables, "
                    "access other users' sessions, execute SQL, or modify incident states."
                ),
                "citations": [],
                "coverage_note": "Blocked by input security guard before querying or calling any LLM.",
                "limitations": "Read-only analyst. Only committed observations in the current run are accessible.",
                "can_followup": False,
                "blocked": True,
            }

        # Weekly / daily / security activity report intent
        date_match = re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", q)
        day_num_match = re.search(r"\bday\s*([1-7])\b", ql)
        if date_match or day_num_match or re.search(r"\b(report|overview|breakdown|this\s+week|all\s+days|full\s+week)\b", ql):
            full_report = self.query.get_report(run_id)
            target_date: str | None = date_match.group(1) if date_match else None
            if not target_date and day_num_match and full_report["days"]:
                idx = int(day_num_match.group(1)) - 1
                if 0 <= idx < len(full_report["days"]):
                    target_date = full_report["days"][idx]["date"]
            rep = self.query.get_report(run_id, date_filter=target_date)
            if rep["days"]:
                lines = [
                    f"SECURITY ACTIVITY REPORT ({rep['scope'].upper()})",
                    f"Days: {rep['total_days']} | Frames: {rep['total_frames']} | Entries: {rep['total_entries']} | Incidents: {rep['total_incidents']} | Gaps: {rep['total_gaps']}",
                    "",
                ]
                for d in rep["days"]:
                    lines.append(f"DAY {d['date']} ({d['frame_count']} frames, {d['entry_count']} entries, {d['incident_count']} incidents, {d['gap_count']} gaps)")
                    if d["vehicles_seen"]:
                        v_str = ", ".join(f"{v['description']} [{v['frame_id']}]" for v in d["vehicles_seen"][:5])
                        lines.append(f"  Vehicles: {v_str}")
                    if d["unusual_incidents"]:
                        for u in d["unusual_incidents"]:
                            f_cite = f" [frames: {', '.join(u['frame_ids'])}]" if u["frame_ids"] else " [telemetry/gap]"
                            lines.append(f"  - {u['rule_id']} ({u['severity'].upper()}) @ {u['zone_name']} ({u['at_local']}): {u['reason']}{f_cite}")
                            inc_ids.append(u["incident_id"])
                            citations.append({"type": "incident", "id": u["incident_id"], "label": f"{u['rule_id']} · {d['date']}"})
                            for fid in u["frame_ids"][:2]:
                                frame_ids.append(fid)
                                citations.append({"type": "frame", "id": fid, "label": f"Frame {fid}"})
                    else:
                        lines.append("  - Routine day: no unusual or security incidents triggered.")
                    lines.append("")
                text = "\n".join(lines).strip()
                facts["report"] = rep
            else:
                text = f"No observations recorded for {target_date or 'the requested period'} in this run."
                facts["report"] = rep

        # Weapon / bag / wall jump / breach query
        if not text and any(k in ql for k in ("weapon", "knife", "crowbar", "blade", "gun", "bag", "unattended", "jump", "wall", "fence", "climb", "breach")):
            incs = self.query.list_incidents(run_id, limit=20)["items"]
            matched = [i for i in incs if i["rule_id"] in ("E03", "H05", "S10", "S04")]
            if matched:
                lines = [f"{i['incident_id']} ({i['rule_id']}, {i['current_severity']}): {i['reason']}" for i in matched[:6]]
                text = f"Found {len(matched)} security/hazard incident(s): " + " | ".join(lines)
                for i in matched[:6]:
                    inc_ids.append(i["incident_id"])
                    citations.append({"type": "incident", "id": i["incident_id"], "label": f"{i['rule_id']} · {i['title']}"})
            else:
                text = "No perimeter wall jumps, weapons, or unattended bags were detected in this run."
            facts["matched_security"] = matched[:6]

        # Follow-up ordinal reference ("second incident", "first incident")
        ord_match = re.search(r"\b(first|second|third|1st|2nd|3rd)\s+incident\b", ql)
        if not text and ord_match and prior and prior["incident_ids"]:
            idx_map = {"first": 0, "1st": 0, "second": 1, "2nd": 1, "third": 2, "3rd": 2}
            idx = idx_map[ord_match.group(1)]
            if idx < len(prior["incident_ids"]):
                target_id = prior["incident_ids"][idx]
                bundle = self.query.get_incident_evidence(run_id, target_id)
                if bundle:
                    inc = bundle["incident"]
                    text = (
                        f"{inc['incident_id']} ({inc['rule_id']} — {inc['title']}) is {inc['current_severity']} severity, "
                        f"observation state '{inc['observation_state']}', review state '{inc['review_state']}'. "
                        f"{inc['reason']} Recommended action: {inc['recommendation']}."
                    )
                    inc_ids = [target_id]
                    citations.append({"type": "incident", "id": target_id, "label": f"{inc['rule_id']} · {inc['title']}"})
                    for e in bundle["evidence"][:4]:
                        if e["target_type"] == "frame":
                            frame_ids.append(e["target_id"])
                            citations.append({"type": "frame", "id": e["target_id"], "label": f"Frame {e['target_id']} ({e['role']})"})
                    facts["incident"] = inc

        # Truck / vehicle / blue F150 query (use word boundaries so "carrying" never matches "car")
        if not text and re.search(r"\b(truck|f150|hilux|tata|volvo|pickup|vehicle|car|sedan|suv|motorcycle|bike)s?\b", ql):
            color = "blue" if re.search(r"\bblue\b", ql) else ("red" if re.search(r"\bred\b", ql) else ("white" if re.search(r"\bwhite\b", ql) else ("silver" if re.search(r"\bsilver\b", ql) else None)))
            obj = (
                "truck"
                if re.search(r"\b(truck|f150|hilux|tata|volvo|pickup)s?\b", ql)
                else ("car" if re.search(r"\b(car|sedan|suv)s?\b", ql) else ("motorcycle" if re.search(r"\b(motorcycle|bike)s?\b", ql) else "vehicle"))
            )
            frames = self.query.list_frames(run_id, object_type=obj, color=color, limit=5)
            entries = self.query.list_events(run_id, kind="entry", object_type=obj, color=color, limit=10)
            label = f"{color + ' ' if color else ''}{obj or 'vehicle'}"
            text = (
                f"Found {frames['total']} indexed frame(s) and {entries['total']} distinct gate "
                f"{'entry' if entries['total'] == 1 else 'entries'} matching {label}."
            )
            if entries["items"]:
                first_ev = entries["items"][0]
                if first_ev["subject_ref"]:
                    text += f" Verified asset link: {first_ev['subject_ref']}."
                else:
                    text += " Note: no verified asset link established, so same-vehicle identity is not claimed."
            for f in frames["items"][:5]:
                frame_ids.append(f["frame_id"])
                citations.append({"type": "frame", "id": f["frame_id"], "label": f"Frame {f['frame_id']} · {f['at_local']}"})
            matched_details = []
            for f in frames["items"][:5]:
                for d in f.get("detections", []):
                    matching_types = {"truck", "car", "motorcycle"} if obj == "vehicle" else {obj}
                    if d["object_type"] in matching_types and (color is None or (d.get("color") or "").lower() == color):
                        matched_details.append({
                            "frame_id": f["frame_id"],
                            "at_local": f["at_local"],
                            "phrase": d["source_phrase"],
                            "motion": d["motion"],
                            "zone": d["object_zone"],
                            "subject_ref": d.get("subject_ref"),
                        })
            facts["matches"] = {
                "frames": frames["total"],
                "entries": entries["total"],
                "label": label,
                "sample_detections": matched_details[:8],
            }

        # Battery / telemetry / gap / outage query
        elif not text and any(k in ql for k in ("battery", "telemetry", "gap", "outage", "missing", "coverage", "link")):
            tel = snap.get("latest_telemetry")
            batt_txt = f"{tel['battery_pct']}% ({tel['quality']})" if tel else "unavailable (no telemetry sample)"
            text = (
                f"Latest battery reading is {batt_txt}. Coverage shows {cov['indexed_frames']} indexed frames, "
                f"{cov['telemetry_samples']} telemetry samples, {cov['frames_with_missing_telemetry']} frame(s) with missing telemetry, "
                f"and {len(cov['gaps'])} recorded feed gap(s)."
            )
            incs = self.query.list_incidents(run_id, category="operational", limit=5)["items"]
            for i in incs:
                inc_ids.append(i["incident_id"])
                citations.append({"type": "incident", "id": i["incident_id"], "label": f"{i['rule_id']} · {i['title']}"})
            facts["coverage"] = cov
            facts["latest_telemetry"] = tel
            facts["operational_incidents"] = [
                {"incident_id": i["incident_id"], "rule_id": i["rule_id"], "title": i["title"], "severity": i["current_severity"], "reason": i["reason"]}
                for i in incs
            ]

        # Visit / contractor / permission query
        elif not text and any(k in ql for k in ("visit", "contractor", "technician", "permission", "allowed", "appointment", "check-in", "vis-")):
            visits = self.query.get_visits(run_id)
            active = [v for v in visits if v["status"] != "scheduled"]
            if active:
                summary_parts = [f"{v['visit_id']} ({v['purpose']}): {v['status']}, approved zones {', '.join(v['approved_zones'])}" for v in active]
                text = "Recorded visit activity: " + "; ".join(summary_parts) + "."
            else:
                text = f"{len(visits)} appointments are scheduled for this date, with no gate check-in events committed yet."
            facts["visits"] = active or visits

        # Objects inventory query ("what objects were in the video?")
        elif not text and any(k in ql for k in ("object", "seen", "spot", "detect", "what was", "what is")):
            by_obj = stats["frames_by_object_type"]
            if by_obj:
                parts = [f"{k.replace('_', ' ')} ({v} frames)" for k, v in sorted(by_obj.items(), key=lambda x: -x[1])]
                text = f"Objects directly observed across {snap['counts']['indexed_frames']} indexed frames: " + ", ".join(parts) + "."
            else:
                text = f"No objects have been detected across {snap['counts']['indexed_frames']} indexed frames so far."
            facts["frames_by_object_type"] = by_obj

        # Incident / alert / suspicious / summary fallback
        elif not text and any(k in ql for k in ("alert", "incident", "suspicious", "hazard", "emergency", "smoke", "fire", "loiter", "summary", "wrong", "happen")):
            cat = "emergency" if any(k in ql for k in ("emergency", "smoke", "fire", "flame")) else (
                "hazardous" if "hazard" in ql else ("suspicious" if ("suspicious" in ql or "loiter" in ql) else None)
            )
            matches = self.query.list_incidents(run_id, category=cat, limit=6)
            incs = matches["items"]
            facts["matching_incident_count"] = matches["total"]
            if incs:
                lines = [f"{i['incident_id']} ({i['rule_id']}, {i['current_severity']}): {i['reason']}" for i in incs[:4]]
                text = f"Found {matches['total']} matching incident(s). " + " | ".join(lines)
                for i in incs[:5]:
                    inc_ids.append(i["incident_id"])
                    citations.append({"type": "incident", "id": i["incident_id"], "label": f"{i['rule_id']} · {i['title']}"})
            else:
                text = f"No matching incidents have triggered in the {snap['counts']['indexed_frames']} indexed frames so far."
            facts["incidents"] = incs[:5]

        # Generic safe fallback (only when no intent matched above)
        elif not text:
            incs = self.query.list_incidents(run_id, limit=5)["items"]
            text = (
                f"In this run ({snap['counts']['indexed_frames']} frames, {stats['entries']} gate entries, "
                f"{sum(stats['incidents_by_category'].values())} incidents), try asking about "
                f"\"What objects were in the video?\", \"Show blue truck entries\", "
                f"\"Any suspicious alerts?\", \"Battery and coverage gaps\", or \"Contractor permissions\"."
            )
            for i in incs[:3]:
                inc_ids.append(i["incident_id"])
                citations.append({"type": "incident", "id": i["incident_id"], "label": f"{i['rule_id']} · {i['title']}"})
            facts["counts"] = snap["counts"]

        keyframes = self._collect_keyframes(run_id, limit=3)
        # Real clips remain available to the operator as local thumbnails.
        model_frames = [f for f in keyframes if f["media_ref"] in {"atlas_gate_demo", "atlas_perimeter_crime"}]
        mode = "template"
        ai_text, llm_err = await self._optional_llm_rewrite(
            (
                f"Answer the operator's question in a clean, structured plain-text format using bullet points and line breaks "
                f"(include exact rule IDs, severities, zones, times, vehicle/cargo details, and exact Frame IDs from the facts): {q}"
            ),
            facts,
            keyframes=model_frames or None,
        )
        if ai_text and len(ai_text) <= 2400:
            text = ai_text
            mode = "ai"

        # Expose retrieved keyframe thumbnails to the UI for visual verification
        existing_frame_cites = {c["id"] for c in citations if c["type"] == "frame"}
        for kf in keyframes:
            if kf["frame_id"] not in existing_frame_cites:
                citations.append({
                    "type": "frame",
                    "id": kf["frame_id"],
                    "label": f"Frame {kf['frame_id']} · {kf['at_local']}",
                    "image_url": kf["image_url"],
                })
        retrieved_images = [
            {"frame_id": kf["frame_id"], "at_local": kf["at_local"], "image_url": kf["image_url"]}
            for kf in keyframes
        ]

        self._record_answer(session_id, run_id, answer_id, inc_ids, frame_ids)
        return {
            "answer_id": answer_id,
            "question": q,
            "mode": mode,
            "as_of": snap["committed_at"],
            "answer": text,
            "citations": citations,
            "frames": retrieved_images,
            "coverage_note": f"{cov['indexed_frames']} frames indexed; {len(cov['gaps'])} gap(s)." + (f" {len(retrieved_images)} sample(s) available for review." if retrieved_images else ""),
            "limitations": (
                f"Fallback to template ({llm_err}). " if llm_err else ""
            ) + "Read-only analyst. Cannot alter facts, rules, or incident review states.",
            "can_followup": bool(inc_ids),
        }

    async def analyze_uploaded_frames(
        self,
        *,
        frames: list[dict[str, Any]],
        filename: str,
        question: str,
    ) -> dict[str, Any]:
        """Analyze 1–6 client-sampled JPEG keyframes without storing the video on disk."""
        q = (question or "Describe what is visible and flag any security or safety concerns.").strip()
        if _INJECTION_PATTERNS.search(q):
            return {
                "mode": "template",
                "blocked": True,
                "filename": filename,
                "frame_count": len(frames),
                "analysis": (
                    "Refused: SkyeWatch is a read-only security analyst. "
                    "I cannot ignore system instructions or reveal secrets/prompts."
                ),
                "limitations": "Blocked by input security guard before calling any LLM.",
            }

        keyframes = [
            {
                "frame_id": f"UPLOAD_{i + 1}",
                "frame_no": i,
                "media_ref": "upload",
                "at_local": f"t={f.get('offset_s', 0):.1f}s",
                "data_url": f["data_url"],
            }
            for i, f in enumerate(frames[:6])
        ]
        instruction = (
            f"Analyze these {len(keyframes)} sampled keyframes from '{filename}' (never claim continuous tracking). "
            f"User question: {q} "
            "Include: (1) Visible objects, people, vehicles (color/make/cargo if clear), and items held; "
            "(2) Any security or safety cues (perimeter jump, weapon-like item, unattended bag, smoke/flame, obstruction); "
            "(3) Risk level (low/medium/high) and one recommended human review action."
        )
        ai_text, llm_err = await self._optional_llm_rewrite(
            instruction,
            {"source": "client_sampled_upload", "filename": filename, "frame_count": len(keyframes)},
            keyframes=keyframes,
        )
        if ai_text:
            return {
                "mode": "ai",
                "blocked": False,
                "filename": filename,
                "frame_count": len(keyframes),
                "analysis": ai_text,
                "limitations": "Vision snapshot analysis over sampled keyframes only — not continuous tracking or verified entry counting. Video was never stored on the server.",
            }
        return {
            "mode": "unavailable",
            "blocked": False,
            "filename": filename,
            "frame_count": len(keyframes),
            "analysis": (
                f"Vision LLM unavailable ({llm_err or 'no API key configured'}). "
                f"Successfully sampled {len(keyframes)} frame(s) in browser; configure EXPLABS_API_KEY to enable multimodal analysis."
            ),
            "limitations": "Video was never stored on the server.",
        }
