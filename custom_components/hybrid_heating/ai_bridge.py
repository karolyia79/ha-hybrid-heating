"""Dual-layer closed-vocabulary AI <-> ML communication bridge (v2.5.1).

Supports two cleanly separated transport profiles sharing ONE symmetric protocol & ML safety gate:
1. local_http (HH-VEC): ultra-compact positional float vector JSON (~120 B) + cursor /sync + /feedback.
2. gemini_api (HH-CTX): anonymized aggregated context + closed op_code legend -> Google Gemini API.

Strict invariants:
- OFF by default; when disabled or unconfigured (no_endpoint), performs ZERO network I/O.
- Never blocks the 30s heating coordinator loop; silent 5-min backoff on network/API errors.
- Both providers MUST respond using the exact closed op_code dictionary (0..5) owned by the ML layer.
- Zero personal or raw HA entity_id names ever leave the house toward external APIs.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from typing import Any, Callable
import urllib.error
import urllib.parse
import urllib.request

from homeassistant.core import HomeAssistant

from .const import (
    AI_ML_FEATURE_LAYOUT,
    AI_ML_ID_TO_REASON,
    AI_ML_OP_BOUNDS,
    AI_ML_OP_CODES,
    AI_ML_PROTO_VER,
    CONF_AI_ML_API_KEY,
    CONF_AI_ML_BRIDGE_MODE,
    CONF_AI_ML_ENDPOINT_URL,
    CONF_AI_ML_LINK_ENABLED,
    CONF_AI_ML_MODEL,
    CONF_AI_ML_POLL_INTERVAL_MIN,
    CONF_AI_ML_PROVIDER,
    CONF_AI_ML_REQUIRE_REVIEW,
    DEFAULT_AI_ML_API_KEY,
    DEFAULT_AI_ML_BRIDGE_MODE,
    DEFAULT_AI_ML_ENDPOINT_URL,
    DEFAULT_AI_ML_LINK_ENABLED,
    DEFAULT_AI_ML_MODEL,
    DEFAULT_AI_ML_POLL_INTERVAL_MIN,
    DEFAULT_AI_ML_PROVIDER,
    DEFAULT_AI_ML_REQUIRE_REVIEW,
)
from .ml_store import HybridHeatingMLStore

_LOGGER = logging.getLogger(__name__)

OFFLINE_BACKOFF_SEC = 300.0
DEFAULT_HTTP_TIMEOUT_SEC = 3.0
GEMINI_HTTP_TIMEOUT_SEC = 12.0
DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"


def compute_feature_sig() -> str:
    """Deterministic fingerprint of the positional ML feature vector layout."""
    raw = "|".join(AI_ML_FEATURE_LAYOUT)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:10]


FEATURE_SIG = compute_feature_sig()


def _num_or_zero(val: float | int | None, digits: int = 2) -> float:
    if val is None:
        return 0.0
    try:
        return round(float(val), digits)
    except (TypeError, ValueError):
        return 0.0


def build_feature_vector(
    *,
    buffer_top_c: float | None = None,
    flow_c: float | None = None,
    buffer_ret_c: float | None = None,
    ambient_c: float | None = None,
    indoor_avg_c: float | None = None,
    in_energy_wh: float | None = None,
    out_heat_wh: float | None = None,
    delta_t_c: float | None = None,
    hx_drop_c: float | None = None,
    decay_dt_per_h: float | None = None,
    is_mild_outside: bool = False,
    is_priming_or_antistick: bool = False,
) -> list[float]:
    """Builds the exact fixed-order numerical feature vector matching AI_ML_FEATURE_LAYOUT."""
    return [
        _num_or_zero(buffer_top_c, 1),
        _num_or_zero(flow_c, 1),
        _num_or_zero(buffer_ret_c, 1),
        _num_or_zero(ambient_c, 1),
        _num_or_zero(indoor_avg_c, 1),
        _num_or_zero(in_energy_wh, 1),
        _num_or_zero(out_heat_wh, 1),
        _num_or_zero(delta_t_c, 2),
        _num_or_zero(hx_drop_c, 2),
        _num_or_zero(decay_dt_per_h, 3),
        1.0 if is_mild_outside else 0.0,
        1.0 if is_priming_or_antistick else 0.0,
    ]


def build_local_infer_packet(
    req_id: int,
    eco_sig_id: str,
    ts_unix: float,
    x_vec: list[float],
    target_map: list[dict[str, Any]],
) -> dict[str, Any]:
    """Layer 1 (HH-VEC): ultra-compact positional vector packet for local numerical AI models."""
    return {
        "v": AI_ML_PROTO_VER,
        "fsig": FEATURE_SIG,
        "req": int(req_id),
        "eco": str(eco_sig_id or "default"),
        "t": int(ts_unix),
        "x": x_vec,
        "map": [[str(m["role"]), int(m["idx"])] for m in target_map],
    }


def build_local_sync_packet(eco_sig_id: str, batch: dict[str, Any]) -> dict[str, Any]:
    """Layer 1 (HH-VEC): compact cursor batch of unsynced samples, coded interventions & human feedback."""
    return {
        "v": AI_ML_PROTO_VER,
        "fsig": FEATURE_SIG,
        "eco": str(eco_sig_id or "default"),
        "samples": [
            [s["id"], s["ts"], s["x"], s["anom"], s["excl"]]
            for s in (batch.get("samples") or [])
        ],
        "interventions": [
            [iv["id"], iv["ts"], iv["op"], iv["idx"], iv["val"]]
            for iv in (batch.get("interventions") or [])
        ],
        "feedback": [
            [fb["req"], fb["id"], fb["op"], fb["idx"], fb["val"], fb["reason_id"], fb["approved"]]
            for fb in (batch.get("feedback") or [])
        ],
    }


def build_gemini_request_body(
    req_id: int,
    eco_sig_id: str,
    ts_unix: float,
    x_vec: list[float],
    target_map: list[dict[str, Any]],
    summary: dict[str, Any],
    batch: dict[str, Any],
) -> dict[str, Any]:
    """Layer 2 (HH-CTX): anonymized predictive context payload for Google Gemini API.
    Strictly strips all personal / raw HA entity_id strings and enforces closed op_code JSON output."""
    anon_targets = [[str(m["role"]), int(m["idx"])] for m in target_map]
    anon_feedback = [
        [fb["req"], fb["op"], fb["idx"], fb["val"], fb["reason_id"], fb["approved"]]
        for fb in (batch.get("feedback") or [])[-12:]
    ]
    ctx = {
        "v": AI_ML_PROTO_VER,
        "fsig": FEATURE_SIG,
        "req": int(req_id),
        "eco": str(eco_sig_id or "default"),
        "t": int(ts_unix),
        "x_cols": list(AI_ML_FEATURE_LAYOUT),
        "x_now": x_vec,
        "targets": anon_targets,
        "summary_24h": {
            "n": summary.get("samples_n", 0),
            "amb": summary.get("avg_amb_c"),
            "buf": summary.get("avg_buf_c"),
            "dt": summary.get("avg_dt_c"),
            "hx": summary.get("avg_hx_c"),
            "in_wh": summary.get("sum_in_wh", 0.0),
            "out_wh": summary.get("sum_out_wh", 0.0),
            "anom": summary.get("anom_cnt", 0),
        },
        "recent_x": (summary.get("recent_rows") or [])[-8:],
        "feedback_hist": anon_feedback,
        "op_legend": {
            "0": "NOOP(idx=0,val=0)",
            "1": "AC_OFFSET(idx=ac_idx,val=tenths_C,-10..10)",
            "2": "PREHEAT_LEAD(idx=target_idx,val=min,-10..15)",
            "3": "PV_STORAGE(idx=ac_idx,val=tenths_C,0..10)",
            "4": "BIVALENT_BIAS(idx=0,val=tenths_C,-20..20)",
            "5": "FLAG_ANOMALY(idx=target_idx,val=reason_id_1..5)",
        },
        "reason_legend": {
            "0": "approved",
            "1": "ac_swap",
            "2": "open_window",
            "3": "sensor_fault",
            "4": "manual_change",
            "5": "other",
        },
    }
    instruction = (
        "You are a deterministic thermal-physics advisor for a residential hybrid heating ML gate. "
        "Reply ONLY with valid JSON matching exactly: "
        '{"v":1,"req":<req_id>,"ops":[[op_code,target_idx,val_int,confidence_0_100,ttl_sec]]}. '
        "Use ONLY op_code 0..5 from op_legend and target_idx from targets. "
        "If no adjustment is needed, return ops:[[0,0,0,100,900]]. No prose, no markdown."
    )
    return {
        "systemInstruction": {"parts": [{"text": instruction}]},
        "contents": [
            {
                "role": "user",
                "parts": [{"text": json.dumps(ctx, separators=(",", ":"))}],
            }
        ],
        "generationConfig": {
            "temperature": 0.1,
            "maxOutputTokens": 256,
            "responseMimeType": "application/json",
        },
    }


def extract_protocol_payload(raw_response: Any, provider: str) -> dict[str, Any]:
    """Extracts the unified {'v', 'req', 'ops'} dict from either local_http JSON or Gemini API envelope."""
    if isinstance(raw_response, (bytes, bytearray)):
        raw_response = json.loads(raw_response.decode("utf-8"))
    elif isinstance(raw_response, str):
        cleaned = raw_response.strip()
        m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.S)
        if m:
            cleaned = m.group(1)
        raw_response = json.loads(cleaned)

    if not isinstance(raw_response, dict):
        raise ValueError("response_not_object")

    if provider == "gemini_api" and "candidates" in raw_response:
        cands = raw_response.get("candidates") or []
        if not cands:
            raise ValueError("gemini_empty_candidates")
        parts = ((cands[0].get("content") or {}).get("parts") or [])
        if not parts:
            raise ValueError("gemini_empty_parts")
        text = str(parts[0].get("text") or "").strip()
        m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
        if m:
            text = m.group(1)
        parsed = json.loads(text)
        if not isinstance(parsed, dict):
            raise ValueError("gemini_payload_not_object")
        return parsed

    return raw_response


def decode_and_validate_ops(
    payload: dict[str, Any],
    *,
    expected_req_id: int | None,
    valid_target_indices: set[int],
    issued_ts: float,
    now_ts: float,
    bridge_mode: str,
    require_review: bool,
) -> dict[str, Any]:
    """Single symmetric decoder & deterministic ML safety gate for ALL AI providers.
    Every returned item gets an explicit verdict: pass | shadow_pass | hold | reject | expired."""
    if not isinstance(payload, dict):
        return {"ok": False, "error": "invalid_payload", "decisions": []}

    try:
        p_ver = int(payload.get("v"))
    except (TypeError, ValueError):
        return {"ok": False, "error": "missing_proto_ver", "decisions": []}
    if p_ver != AI_ML_PROTO_VER:
        return {"ok": False, "error": f"proto_mismatch:{p_ver}!={AI_ML_PROTO_VER}", "decisions": []}

    try:
        req_id = int(payload.get("req"))
    except (TypeError, ValueError):
        return {"ok": False, "error": "missing_req_id", "decisions": []}
    if expected_req_id is not None and req_id != int(expected_req_id):
        return {"ok": False, "error": f"stale_req:{req_id}!={expected_req_id}", "decisions": []}

    raw_ops = payload.get("ops")
    if not isinstance(raw_ops, list):
        return {"ok": False, "error": "invalid_ops_list", "decisions": []}

    decisions: list[dict[str, Any]] = []
    for item in raw_ops[:16]:
        if not isinstance(item, (list, tuple)) or len(item) < 5:
            decisions.append({
                "op_code": -1, "target_idx": 0, "val_int": 0, "confidence": 0, "ttl_sec": 0,
                "verdict": "reject", "reason": "malformed_op_tuple", "quarantine": False,
            })
            continue
        try:
            op_code = int(item[0])
            target_idx = int(item[1])
            val_int = int(item[2])
            conf = max(0, min(100, int(item[3])))
            ttl_sec = int(item[4])
        except (TypeError, ValueError):
            decisions.append({
                "op_code": -1, "target_idx": 0, "val_int": 0, "confidence": 0, "ttl_sec": 0,
                "verdict": "reject", "reason": "non_numeric_op_fields", "quarantine": False,
            })
            continue

        if op_code not in AI_ML_OP_CODES:
            decisions.append({
                "op_code": op_code, "target_idx": target_idx, "val_int": val_int,
                "confidence": conf, "ttl_sec": ttl_sec,
                "verdict": "reject", "reason": f"unknown_op:{op_code}", "quarantine": False,
            })
            continue

        if ttl_sec <= 0 or (issued_ts + ttl_sec) < now_ts:
            decisions.append({
                "op_code": op_code, "target_idx": target_idx, "val_int": val_int,
                "confidence": conf, "ttl_sec": ttl_sec,
                "verdict": "expired", "reason": "ttl_expired", "quarantine": False,
            })
            continue

        if target_idx != 0 and target_idx not in valid_target_indices:
            decisions.append({
                "op_code": op_code, "target_idx": target_idx, "val_int": val_int,
                "confidence": conf, "ttl_sec": ttl_sec,
                "verdict": "reject", "reason": f"unknown_target:{target_idx}", "quarantine": False,
            })
            continue

        if op_code == 0:
            decisions.append({
                "op_code": 0, "target_idx": 0, "val_int": 0,
                "confidence": conf, "ttl_sec": ttl_sec,
                "verdict": "pass", "reason": "noop", "quarantine": False,
            })
            continue

        lo, hi = AI_ML_OP_BOUNDS[op_code]
        out_of_bounds = (val_int < lo) or (val_int > hi)
        is_anomaly_op = (op_code == 5)
        low_conf = (conf < 50)

        if is_anomaly_op or out_of_bounds or low_conf:
            reason = (
                f"ai_flag:{AI_ML_ID_TO_REASON.get(val_int, 'other')}"
                if is_anomaly_op
                else (f"out_of_bounds:{val_int}∉[{lo},{hi}]" if out_of_bounds else f"low_confidence:{conf}")
            )
            decisions.append({
                "op_code": op_code, "target_idx": target_idx, "val_int": val_int,
                "confidence": conf, "ttl_sec": ttl_sec,
                "verdict": "hold" if require_review else "reject",
                "reason": reason,
                "quarantine": bool(require_review),
            })
        else:
            verdict = "shadow_pass" if bridge_mode == "shadow_only" else "pass"
            decisions.append({
                "op_code": op_code, "target_idx": target_idx, "val_int": val_int,
                "confidence": conf, "ttl_sec": ttl_sec,
                "verdict": verdict,
                "reason": AI_ML_OP_CODES[op_code],
                "quarantine": False,
            })

    return {"ok": True, "req_id": req_id, "proto_ver": p_ver, "decisions": decisions}


def _default_http_transport(
    method: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    body: dict[str, Any] | None = None,
    timeout: float = DEFAULT_HTTP_TIMEOUT_SEC,
) -> tuple[int, dict[str, Any] | str]:
    """Stdlib blocking HTTP helper executed strictly inside HA executor thread."""
    hdrs = dict(headers or {})
    data_bytes: bytes | None = None
    if body is not None:
        data_bytes = json.dumps(body, separators=(",", ":")).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data_bytes, headers=hdrs, method=method.upper())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            try:
                return int(resp.status), json.loads(raw) if raw.strip() else {}
            except Exception:
                return int(resp.status), raw
    except urllib.error.HTTPError as herr:
        raw = ""
        try:
            raw = herr.read().decode("utf-8", errors="replace")[:300]
        except Exception:
            pass
        return int(herr.code), raw


class HybridHeatingAIBridge:
    """Provider-agnostic, non-blocking AI <-> ML bridge with 4-state health & silent 5-min backoff."""

    def __init__(
        self,
        hass: HomeAssistant,
        ml_store: HybridHeatingMLStore,
        *,
        transport: Callable[..., tuple[int, Any]] | None = None,
    ) -> None:
        self.hass = hass
        self.ml_store = ml_store
        self._transport = transport or _default_http_transport
        self._link_state: str = "disabled"
        self._last_error: str = ""
        self._last_seen_ts: float | None = None
        self._last_poll_mono: float = 0.0
        self._backoff_until_mono: float = 0.0
        self._cycle_in_flight: bool = False
        self._last_verdict: str = "off"

    @property
    def link_state(self) -> str:
        return self._link_state

    @property
    def last_error(self) -> str:
        return self._last_error

    @property
    def last_seen_ts(self) -> float | None:
        return self._last_seen_ts

    @property
    def last_verdict(self) -> str:
        return self._last_verdict

    def resolve_config_state(self, cfg: dict[str, Any]) -> tuple[str, str, str, str, str]:
        """Returns (effective_state_hint, provider, endpoint_url, model, api_key) with ZERO network I/O."""
        link_on = bool(cfg.get(CONF_AI_ML_LINK_ENABLED, DEFAULT_AI_ML_LINK_ENABLED))
        mode = str(cfg.get(CONF_AI_ML_BRIDGE_MODE, DEFAULT_AI_ML_BRIDGE_MODE) or "shadow_only")
        provider = str(cfg.get(CONF_AI_ML_PROVIDER, DEFAULT_AI_ML_PROVIDER) or "none").strip()
        endpoint = str(cfg.get(CONF_AI_ML_ENDPOINT_URL, DEFAULT_AI_ML_ENDPOINT_URL) or "").strip().rstrip("/")
        model = str(cfg.get(CONF_AI_ML_MODEL, DEFAULT_AI_ML_MODEL) or "").strip()
        api_key = str(cfg.get(CONF_AI_ML_API_KEY, DEFAULT_AI_ML_API_KEY) or "").strip()

        if (not link_on) or mode == "off":
            self._link_state = "disabled"
            self._last_verdict = "off"
            return ("disabled", provider, endpoint, model, api_key)

        if provider == "local_http":
            if not endpoint:
                self._link_state = "no_endpoint"
                return ("no_endpoint", provider, endpoint, model, api_key)
        elif provider == "gemini_api":
            if not api_key:
                self._link_state = "no_endpoint"
                return ("no_endpoint", provider, endpoint, model, api_key)
        else:
            self._link_state = "no_endpoint"
            return ("no_endpoint", provider, endpoint, model, api_key)

        if self._link_state in ("disabled", "no_endpoint"):
            self._link_state = "offline"
        return (self._link_state, provider, endpoint, model, api_key)

    async def _call_http(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        body: dict[str, Any] | None = None,
        timeout: float = DEFAULT_HTTP_TIMEOUT_SEC,
    ) -> tuple[int, Any]:
        if hasattr(self.hass, "async_add_executor_job"):
            return await self.hass.async_add_executor_job(
                lambda: self._transport(method, url, headers=headers, body=body, timeout=timeout)
            )
        return self._transport(method, url, headers=headers, body=body, timeout=timeout)

    def _mark_offline(self, err_msg: str, now_mono: float) -> None:
        prev = self._link_state
        self._link_state = "offline"
        self._last_error = str(err_msg)[:240]
        self._backoff_until_mono = now_mono + OFFLINE_BACKOFF_SEC
        if prev != "offline":
            _LOGGER.info("AI-ML bridge transitioned to offline (%s); silent %ds backoff active.", self._last_error, int(OFFLINE_BACKOFF_SEC))

    def _mark_online(self, now_ts: float) -> None:
        self._link_state = "online"
        self._last_error = ""
        self._last_seen_ts = now_ts
        self._backoff_until_mono = 0.0

    async def async_test_connection(self, cfg: dict[str, Any]) -> dict[str, Any]:
        """Explicit user-triggered connection probe for local_http (/health) or gemini_api."""
        state_hint, provider, endpoint, model, api_key = self.resolve_config_state(cfg)
        now_ts = time.time()
        now_mono = time.monotonic()

        if state_hint in ("disabled", "no_endpoint"):
            await self.ml_store.async_update_sync_state(provider, link_state=state_hint, last_error="")
            return {"ok": False, "link_state": state_hint, "provider": provider, "error": state_hint}

        try:
            if provider == "local_http":
                hdrs = {"Authorization": f"Bearer {api_key}"} if api_key else {}
                code, resp = await self._call_http("GET", f"{endpoint}/health", headers=hdrs, timeout=DEFAULT_HTTP_TIMEOUT_SEC)
                if 200 <= code < 300:
                    self._mark_online(now_ts)
                    await self.ml_store.async_update_sync_state(provider, link_state="online", last_seen_ts=now_ts, last_error="")
                    return {"ok": True, "link_state": "online", "provider": provider, "http_status": code, "info": resp}
                self._mark_offline(f"HTTP {code}", now_mono)
                await self.ml_store.async_update_sync_state(provider, link_state="offline", last_error=self._last_error)
                return {"ok": False, "link_state": "offline", "provider": provider, "error": self._last_error}

            if provider == "gemini_api":
                eff_model = model or DEFAULT_GEMINI_MODEL
                base = endpoint or GEMINI_API_BASE
                url = f"{base}/{urllib.parse.quote(eff_model, safe='')}?key={urllib.parse.quote(api_key, safe='')}"
                code, resp = await self._call_http("GET", url, timeout=GEMINI_HTTP_TIMEOUT_SEC)
                if 200 <= code < 300:
                    self._mark_online(now_ts)
                    await self.ml_store.async_update_sync_state(provider, link_state="online", last_seen_ts=now_ts, last_error="")
                    return {"ok": True, "link_state": "online", "provider": provider, "model": eff_model, "http_status": code}
                self._mark_offline(f"Gemini HTTP {code}", now_mono)
                await self.ml_store.async_update_sync_state(provider, link_state="offline", last_error=self._last_error)
                return {"ok": False, "link_state": "offline", "provider": provider, "error": self._last_error}
        except Exception as err:
            self._mark_offline(str(err), now_mono)
            await self.ml_store.async_update_sync_state(provider, link_state="offline", last_error=self._last_error)
            return {"ok": False, "link_state": "offline", "provider": provider, "error": self._last_error}

        return {"ok": False, "link_state": "no_endpoint", "provider": provider, "error": "unsupported_provider"}

    async def async_sync_cursor_batch(self, cfg: dict[str, Any], eco_sig_id: str) -> dict[str, Any]:
        """Pushes unsynced samples/interventions/resolved-feedback using provider's independent cursor."""
        state_hint, provider, endpoint, _model, api_key = self.resolve_config_state(cfg)
        if state_hint in ("disabled", "no_endpoint"):
            return {"ok": False, "link_state": state_hint, "synced": False}

        batch = await self.ml_store.async_get_unsynced_batch(provider, eco_sig_id=eco_sig_id)
        n_s = len(batch["samples"])
        n_i = len(batch["interventions"])
        n_f = len(batch["feedback"])

        if provider == "gemini_api":
            # Gemini is stateless per request; cursor advances when included in generateContent context
            return {
                "ok": True,
                "link_state": self._link_state,
                "provider": provider,
                "queued_samples": n_s,
                "queued_interventions": n_i,
                "queued_feedback": n_f,
                "mode": "bundled_on_infer",
            }

        if n_s == 0 and n_i == 0 and n_f == 0:
            return {"ok": True, "link_state": self._link_state, "provider": provider, "pushed": 0}

        now_ts = time.time()
        now_mono = time.monotonic()
        try:
            pkt = build_local_sync_packet(eco_sig_id, batch)
            hdrs = {"Authorization": f"Bearer {api_key}"} if api_key else {}
            code, _resp = await self._call_http("POST", f"{endpoint}/sync", headers=hdrs, body=pkt, timeout=DEFAULT_HTTP_TIMEOUT_SEC)
            if 200 <= code < 300:
                self._mark_online(now_ts)
                await self.ml_store.async_update_sync_state(
                    provider,
                    link_state="online",
                    last_seen_ts=now_ts,
                    last_error="",
                    last_synced_sample_id=batch["max_sample_id"],
                    last_synced_intervention_id=batch["max_intervention_id"],
                    last_synced_review_id=batch["max_review_id"],
                )
                return {
                    "ok": True,
                    "link_state": "online",
                    "provider": provider,
                    "pushed_samples": n_s,
                    "pushed_interventions": n_i,
                    "pushed_feedback": n_f,
                }
            self._mark_offline(f"sync HTTP {code}", now_mono)
            await self.ml_store.async_update_sync_state(provider, link_state="offline", last_error=self._last_error)
            return {"ok": False, "link_state": "offline", "error": self._last_error}
        except Exception as err:
            self._mark_offline(f"sync error: {err}", now_mono)
            await self.ml_store.async_update_sync_state(provider, link_state="offline", last_error=self._last_error)
            return {"ok": False, "link_state": "offline", "error": self._last_error}

    async def async_run_cycle(
        self,
        cfg: dict[str, Any],
        *,
        eco_sig_id: str,
        x_vec: list[float],
        on_quarantine: Callable[[str, str], None] | None = None,
        force: bool = False,
    ) -> dict[str, Any]:
        """Executes one non-blocking AI inference + cursor sync cycle respecting poll interval & 5-min backoff."""
        state_hint, provider, endpoint, model, api_key = self.resolve_config_state(cfg)
        if state_hint in ("disabled", "no_endpoint"):
            return {"ok": False, "link_state": state_hint, "skipped": True}

        now_mono = time.monotonic()
        if not force:
            if self._cycle_in_flight:
                return {"ok": False, "link_state": self._link_state, "skipped": "in_flight"}
            if self._backoff_until_mono > now_mono:
                return {"ok": False, "link_state": "offline", "skipped": "backoff"}
            poll_sec = max(600.0, float(cfg.get(CONF_AI_ML_POLL_INTERVAL_MIN, DEFAULT_AI_ML_POLL_INTERVAL_MIN) or 60) * 60.0)
            if self._last_poll_mono > 0 and (now_mono - self._last_poll_mono) < poll_sec:
                return {"ok": False, "link_state": self._link_state, "skipped": "poll_interval"}

        self._cycle_in_flight = True
        self._last_poll_mono = now_mono
        try:
            now_ts = time.time()
            bridge_mode = str(cfg.get(CONF_AI_ML_BRIDGE_MODE, DEFAULT_AI_ML_BRIDGE_MODE) or "shadow_only")
            require_review = bool(cfg.get(CONF_AI_ML_REQUIRE_REVIEW, DEFAULT_AI_ML_REQUIRE_REVIEW))
            target_map = self.ml_store.get_target_map(eco_sig_id)
            valid_indices = {int(m["idx"]) for m in target_map}
            req_id = await self.ml_store.async_next_req_id(provider)

            if provider == "local_http":
                await self.async_sync_cursor_batch(cfg, eco_sig_id)
                pkt = build_local_infer_packet(req_id, eco_sig_id, now_ts, x_vec, target_map)
                hdrs = {"Authorization": f"Bearer {api_key}"} if api_key else {}
                code, raw_resp = await self._call_http(
                    "POST", f"{endpoint}/infer", headers=hdrs, body=pkt, timeout=DEFAULT_HTTP_TIMEOUT_SEC
                )
                if not (200 <= code < 300):
                    self._mark_offline(f"infer HTTP {code}", time.monotonic())
                    await self.ml_store.async_update_sync_state(provider, link_state="offline", last_error=self._last_error)
                    return {"ok": False, "link_state": "offline", "error": self._last_error}
                self._mark_online(time.time())
                await self.ml_store.async_update_sync_state(provider, link_state="online", last_seen_ts=time.time(), last_error="")

            elif provider == "gemini_api":
                batch = await self.ml_store.async_get_unsynced_batch(provider, eco_sig_id=eco_sig_id, max_samples=16, max_reviews=12)
                summary = await self.ml_store.async_get_recent_context_summary(eco_sig_id, hours=24)
                body = build_gemini_request_body(req_id, eco_sig_id, now_ts, x_vec, target_map, summary, batch)
                eff_model = model or DEFAULT_GEMINI_MODEL
                base = endpoint or GEMINI_API_BASE
                url = f"{base}/{urllib.parse.quote(eff_model, safe='')}:generateContent?key={urllib.parse.quote(api_key, safe='')}"
                code, raw_resp = await self._call_http("POST", url, body=body, timeout=GEMINI_HTTP_TIMEOUT_SEC)
                if not (200 <= code < 300):
                    self._mark_offline(f"Gemini HTTP {code}", time.monotonic())
                    await self.ml_store.async_update_sync_state(provider, link_state="offline", last_error=self._last_error)
                    return {"ok": False, "link_state": "offline", "error": self._last_error}
                self._mark_online(time.time())
                await self.ml_store.async_update_sync_state(
                    provider,
                    link_state="online",
                    last_seen_ts=time.time(),
                    last_error="",
                    last_synced_sample_id=batch["max_sample_id"],
                    last_synced_intervention_id=batch["max_intervention_id"],
                    last_synced_review_id=batch["max_review_id"],
                )
            else:
                return {"ok": False, "link_state": "no_endpoint"}

            # Single symmetric decoder & deterministic ML gate for BOTH local_http and gemini_api
            try:
                proto_payload = extract_protocol_payload(raw_resp, provider)
            except Exception as perr:
                self._last_verdict = "reject"
                return {"ok": False, "link_state": "online", "error": f"decode_error:{perr}", "decisions": []}

            gate_res = decode_and_validate_ops(
                proto_payload,
                expected_req_id=req_id,
                valid_target_indices=valid_indices,
                issued_ts=now_ts,
                now_ts=time.time(),
                bridge_mode=bridge_mode,
                require_review=require_review,
            )
            if not gate_res["ok"]:
                self._last_verdict = "reject"
                return {"ok": False, "link_state": "online", **gate_res}

            quarantined_cnt = 0
            for dec in gate_res["decisions"]:
                self._last_verdict = dec["verdict"]
                if dec.get("quarantine"):
                    quarantined_cnt += 1
                    resolved_t = self.ml_store.resolve_entity_by_idx(eco_sig_id, dec["target_idx"])
                    target_lbl = resolved_t[0] if resolved_t else f"idx_{dec['target_idx']}"
                    op_name = AI_ML_OP_CODES.get(dec["op_code"], str(dec["op_code"]))
                    summ = f"{provider} [{op_name} idx={dec['target_idx']} val={dec['val_int']} conf={dec['confidence']}%] — {dec['reason']}"
                    added = self.ml_store.record_anomaly_review(
                        time.time(),
                        eco_sig_id,
                        source="ai",
                        provider=provider,
                        req_id=req_id,
                        proto_ver=AI_ML_PROTO_VER,
                        op_code=dec["op_code"],
                        target_idx=dec["target_idx"],
                        val_int=dec["val_int"],
                        confidence=dec["confidence"],
                        ttl_sec=dec["ttl_sec"],
                        anomaly_type=dec["reason"],
                        room_or_entity=target_lbl,
                        summary=summ,
                        proposal={"req": req_id, "op": [dec["op_code"], dec["target_idx"], dec["val_int"], dec["confidence"], dec["ttl_sec"]]},
                        ml_verdict=dec["verdict"],
                        dedup_sec=0.0,
                    )
                    if added and on_quarantine is not None:
                        on_quarantine(dec["reason"], summ)

            return {
                "ok": True,
                "link_state": "online",
                "provider": provider,
                "req_id": req_id,
                "quarantined_count": quarantined_cnt,
                "decisions": gate_res["decisions"],
            }
        except Exception as err:
            self._mark_offline(str(err), time.monotonic())
            await self.ml_store.async_update_sync_state(provider, link_state="offline", last_error=self._last_error)
            return {"ok": False, "link_state": "offline", "error": self._last_error}
        finally:
            self._cycle_in_flight = False
