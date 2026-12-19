"""Native Ollama System One choice readout. Only operator profiles select the endpoint."""
from __future__ import annotations

import http.client
import ipaddress
import json
import re
import time
from typing import Any
from urllib.parse import urlsplit

from jjm import errors
from jjm.adapters.base import AdapterOutput, check_weights
from jjm.compile import PLAIN_ASSERTION, CompiledCriterion
from jjm.contract import MAX_REQUEST_BYTES, parse_json_bytes

METHOD = "autotrust:systemone"
NETWORKS = tuple(ipaddress.ip_network(n) for n in (
    "127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10", "::1/128", "fc00::/7",
))


def config(entry: dict[str, Any]) -> dict[str, Any]:
    if set(entry) != {"id", "adapter", "endpoint", "model", "digest"}:
        raise errors.RequestError(errors.INVALID_REQUEST, "AutoTrust needs id, adapter, endpoint, model and digest.")
    model, pin, endpoint = entry["model"], entry["digest"], entry["endpoint"]
    if not isinstance(model, str) or not re.fullmatch(r"autotrust-jev:[a-zA-Z0-9_.-]+", model):
        raise errors.RequestError(errors.INVALID_REQUEST, "Use a tagged AutoTrust model such as autotrust-jev:latest.")
    if not isinstance(pin, str) or not re.fullmatch("[0-9a-f]{64}", pin):
        raise errors.RequestError(errors.INVALID_REQUEST, "Pin the 64-character lowercase digest from /api/tags.")
    try:
        if not isinstance(endpoint, str) or re.search(r"[\s%?#@\\]", endpoint):
            raise ValueError
        url = urlsplit(endpoint)
        if url.scheme != "http" or not url.port or url.path not in ("", "/"):
            raise ValueError
        address = ipaddress.ip_address("127.0.0.1" if url.hostname == "localhost" else url.hostname)
        if not any(address in net for net in NETWORKS):
            raise ValueError
        if url.netloc != (f"[{address}]:{url.port}" if address.version == 6 else f"{url.hostname}:{url.port}"):
            raise ValueError
    except (ValueError, TypeError):
        raise errors.RequestError(errors.INVALID_REQUEST, "Use http://localhost:PORT or a private IP and port.") from None
    return {"adapter": entry["adapter"], "host": str(address), "port": url.port, "model": model, "digest": pin}


def _invalid() -> errors.AdapterError:
    return errors.AdapterError(errors.INCOMPLETE_LABEL_DISTRIBUTION, "Invalid AutoTrust response. Check the model and API.")


class AutoTrust:
    adapter_id = "autotrust-jev"
    adapter_version = "jjm-autotrust-1"
    execution_mode = "real"
    method = METHOD
    upstream_level = None
    numeric_path = "provider_native"
    semantics = "normalized_readout"
    runtime_id = "ollama"
    runtime_version = "unknown"
    dtype = None
    supported_kinds = ("choice", "assertion")
    max_choice_options = 26
    max_context_tokens = None

    def __init__(self, cfg: dict[str, Any]):
        self.cfg = cfg

    def model_identity(self):
        # The server reports its own tag mapping. It cannot attest the actual weights used per inference.
        return {"id": self.cfg["model"], "revision": self.cfg["digest"],
                "revision_status": "operator_attested", "tokenizer_revision": None}

    def settings_identity(self):
        return {"assertion": PLAIN_ASSERTION, "api": "/v1/systemone"}

    def context_tokens(self, state_text, compiled):
        return None

    def _call(self, path, deadline, data=None):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise errors.AdapterError(errors.BACKEND_TIMEOUT, "AutoTrust deadline reached.", True)
        conn = http.client.HTTPConnection(self.cfg["host"], self.cfg["port"], timeout=remaining)
        try:
            if data is None:
                conn.request("GET", path)
            else:
                conn.request("POST", path, json.dumps(data).encode(), {"Content-Type": "application/json"})
            response = conn.getresponse()
            if response.status != 200:
                raise errors.AdapterError(errors.BACKEND_UNAVAILABLE, f"AutoTrust returned HTTP {response.status}.",
                                          response.status >= 500)
            result = parse_json_bytes(response.read(MAX_REQUEST_BYTES + 1))
            if not isinstance(result, dict):
                raise _invalid()
            return result
        except TimeoutError:
            raise errors.AdapterError(errors.BACKEND_TIMEOUT, "AutoTrust timed out.", True) from None
        except (OSError, http.client.HTTPException):
            raise errors.AdapterError(errors.BACKEND_UNAVAILABLE, "Cannot reach the configured AutoTrust API.", True) from None
        except (errors.RequestError, RecursionError, ValueError):
            raise _invalid() from None
        finally:
            conn.close()

    def evaluate(self, state_text, compiled):
        return self.evaluate_with_deadline(state_text, compiled, time.monotonic() + 30)

    def evaluate_with_deadline(self, state_text: str, compiled: CompiledCriterion, deadline: float) -> AdapterOutput:
        model = self.cfg["model"]
        tags = self._call("/api/tags", deadline).get("models")
        if not isinstance(tags, list):
            raise _invalid()
        pins = [m.get("digest") for m in tags if isinstance(m, dict) and m.get("name") == model]
        if pins != [self.cfg["digest"]]:
            raise errors.AdapterError(errors.MODEL_IDENTITY_UNKNOWN,
                                      "AutoTrust tag missing or digest changed. State was withheld.")
        instructions = compiled.question_text
        ids = compiled.outcome_ids
        criteria = dict(zip(ids, compiled.option_texts))
        if compiled.kind == "assertion":
            instructions = PLAIN_ASSERTION["prefix"] + instructions
            criteria = {key: PLAIN_ASSERTION[key] for key in ids}
        question = {"type": "choice", "instructions": instructions, "criteria": criteria}
        body = {"model": model, "state": state_text, "questions": {"verdict": question}}
        reply = self._call("/v1/systemone", deadline, body)
        answers = reply.get("answers")
        if reply.get("model") != model or not isinstance(answers, dict) or set(answers) != {"verdict"}:
            raise _invalid()
        item = answers["verdict"]
        if not isinstance(item, dict) or item.get("type") != "choice":
            raise _invalid()
        probs = item.get("probabilities")
        if (not isinstance(probs, dict) or set(probs) != set(ids)
                or any(type(p) not in (int, float) for p in probs.values())):
            raise _invalid()
        weights = check_weights([probs[key] for key in ids], compiled.k)
        if item.get("choice") != ids[weights.index(max(weights))]:
            raise _invalid()
        return AdapterOutput(weights, prompt_evaluations=None, adapter_calls=1, early_exit="unknown",
                             diagnostics={"tag_digest_matched": True})
