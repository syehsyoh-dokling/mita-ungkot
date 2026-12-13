"""Wellknown (registry) and Sandcovery (sandbox) integrations, against recorded shapes and a local stand-in sandbox."""

from __future__ import annotations

import copy
import json
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

import httpx
import pytest

from mitaungkot.config import get_settings
from mitaungkot.engine.pack import Pack
from mitaungkot.harness import template_model
from mitaungkot.integrations import wellknown
from mitaungkot.integrations.sandcovery import ExecResult, SandboxError, Sandcovery
from mitaungkot.integrations.wellknown import Wellknown, manifest
from mitaungkot.orchestrator import orchestrate

# the bundled pack is refreshed from time to time; ask about the start of its own forecast
_FORECAST = json.loads((Path(__file__).resolve().parents[2] / "data/packs/id-aceh/manifest.json").read_text(encoding="utf-8"))
NOW = datetime.fromisoformat(_FORECAST["layers"]["marine_forecast"]["time_start"].replace("Z", "+00:00")) + timedelta(hours=2)
REQUEST = {"origin": {"lat": 5.58, "lon": 95.28}, "vessel": "perahu_5gt", "fishing_hours": 4}


@pytest.fixture(autouse=True)
def _fresh_registry_cache():
    wellknown._cache.clear()


@pytest.fixture(scope="module")
def pack() -> Pack:
    return Pack(get_settings().packs_dir / "id-aceh")


class LocalBox(Sandcovery):
    """Runs the sandbox command on this machine's Python: proves the script itself, without the network."""

    def __init__(self, fudge: float = 0.0) -> None:
        super().__init__("test-key")
        self.fudge, self.commands = fudge, []

    def run(self, command: str, **_: object) -> ExecResult:
        self.commands.append(command)
        b64 = command.split('b64decode("')[1].split('"')[0]
        code = f"import base64;exec(base64.b64decode('{b64}'))"
        out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=30, check=False)
        stdout = out.stdout
        if self.fudge:
            data = json.loads(stdout)
            for v in data.values():
                v["distance_nm"] = round(v["distance_nm"] * (1 + self.fudge), 2)
            stdout = json.dumps(data)
        return ExecResult("sbx_test", out.returncode, stdout, out.stderr, "local")


# ---------------------------------------------------------------- Sandcovery

def test_sandbox_script_agrees_with_engine(pack: Pack):
    body = orchestrate(REQUEST, pack, template_model, now=NOW, lang="en", sandbox=LocalBox())
    v = body["evidence"]["verification"]
    assert v["sandbox"]["status"] == "ran"
    ids = [r["id"] for r in v["receipts"] if r["id"].startswith("sandbox-")]
    assert ids and all(r["status"] == "agree" for r in v["receipts"] if r["id"].startswith("sandbox-"))
    assert v["receipts"][-1]["extra"]["sandbox_id"] == "sbx_test"
    step = next(s for s in body["trace"] if s["step"] == "sandbox_verify")
    assert step["phase"] == "prove" and step["status"] == "ok"
    assert body["status"] == "answered"


def test_sandbox_disagreement_blocks_a_go(pack: Pack):
    body = orchestrate(REQUEST, pack, template_model, now=NOW, lang="en", sandbox=LocalBox(fudge=0.2))
    assert body["evidence"]["verification"]["status"] == "disagreement"
    assert body["status"] == "refused"  # a "go" may not rest on a figure the sandbox contradicts


def test_no_key_is_reported_not_hidden(pack: Pack):
    body = orchestrate(REQUEST, pack, template_model, now=NOW, lang="en", sandbox=Sandcovery(""))
    step = next(s for s in body["trace"] if s["step"] == "sandbox_verify")
    assert step["status"] == "unavailable" and "API key" in step["detail"]
    assert body["status"] == "answered"  # an absent sandbox never changes the advice
    assert body["evidence"]["verification"]["status"] == "confirmed"


def test_sandcovery_client_lifecycle_and_teardown():
    seen: list[tuple[str, str]] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append((req.method, req.url.path))
        assert req.headers["authorization"] == "Bearer ak_test"
        if req.method == "POST" and req.url.path.endswith("/sandboxes"):
            assert req.headers["idempotency-key"]
            return httpx.Response(200, json={"id": "sbx_1", "provider": "boat"})
        if req.url.path.endswith("/exec"):
            return httpx.Response(200, json={"exit_code": 0, "stdout": "hi\n", "stderr": ""})
        return httpx.Response(204)

    client = Sandcovery("ak_test", client=httpx.Client(transport=httpx.MockTransport(handler)))
    res = client.run("echo hi")
    assert (res.sandbox_id, res.stdout, res.provider) == ("sbx_1", "hi\n", "boat")
    assert seen[-1] == ("DELETE", "/api/v1/sandboxes/sbx_1")  # destroyed after use


def test_sandcovery_destroys_even_when_exec_fails():
    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req.method)
        if req.url.path.endswith("/exec"):
            return httpx.Response(409, json={"error": {"message": "The sandbox is not running."}})
        return httpx.Response(200, json={"id": "sbx_2"})

    client = Sandcovery("ak_test", client=httpx.Client(transport=httpx.MockTransport(handler)))
    with pytest.raises(SandboxError, match="not running"):
        client.run("x")
    assert seen[-1] == "DELETE"


def test_sandbox_script_failure_is_unavailable(pack: Pack):
    class Broken(Sandcovery):
        def run(self, command: str, **_: object) -> ExecResult:
            return ExecResult("sbx_3", 1, "", "python3: not found")

    body = orchestrate(REQUEST, pack, template_model, now=NOW, lang="en", sandbox=Broken("k"))
    step = next(s for s in body["trace"] if s["step"] == "sandbox_verify")
    assert step["status"] == "unavailable" and "exited 1" in step["detail"]


# ---------------------------------------------------------------- Wellknown

RESOLVE = {
    "total": 1,
    "results": [{"id": "ag_1", "handle": "surf", "name": "Surf", "kind": "mcp_server", "status": "live", "statusReason": "Responded 5h ago.", "primaryEndpointUrl": "https://example.test/mcp", "score": 0.5}],
}


def _wk(handler) -> Wellknown:
    return Wellknown("wk_test", client=httpx.Client(transport=httpx.MockTransport(handler)))


def test_wellknown_resolve_keeps_only_known_fields():
    def handler(req: httpx.Request) -> httpx.Response:
        assert req.headers["authorization"] == "Bearer wk_test"
        assert req.url.path.endswith("/search") and req.url.params["status"] == "live"
        return httpx.Response(200, json=RESOLVE)

    out = _wk(handler).resolve("marine forecast")
    assert out["status"] == "ok" and out["recommendation"]["agent"] == "surf" and out["recommendation"]["confidence"] == "observed"
    assert "score" not in out["candidates"][0]


def test_wellknown_failure_is_a_result_not_an_exception():
    out = _wk(lambda req: httpx.Response(429, json={"error": {"code": "rate_limited", "message": "slow down"}})).discover()
    assert out["status"] == "unavailable"


def test_registry_step_in_trace_and_outside_evidence(pack: Pack):
    body = orchestrate(REQUEST, pack, template_model, now=NOW, lang="en", wellknown=_wk(lambda req: httpx.Response(200, json=RESOLVE)))
    step = next(s for s in body["trace"] if s["step"] == "registry_discovery")
    assert step["phase"] == "connect" and step["status"] == "ok"
    assert set(body["registry"]["needs"]) == {"marine_forecast", "sea_surface_temperature", "chlorophyll"}
    assert "registry" not in body["evidence"]  # third-party text never reaches the wording model
    assert body["status"] == "answered"


def test_registry_outage_does_not_change_the_answer(pack: Pack):
    plain = orchestrate(REQUEST, pack, template_model, now=NOW, lang="en")
    down = orchestrate(REQUEST, pack, template_model, now=NOW, lang="en", wellknown=_wk(lambda req: httpx.Response(503, text="down")))
    assert down["status"] == plain["status"]
    assert down["answer"] == plain["answer"]


def test_manifest_matches_real_mcp_tools():
    from mitaungkot import mcp_server

    m = manifest("https://example.test/")
    assert m["endpoints"][0] == {"url": "https://example.test/mcp", "type": "mcp_streamable_http", "auth": "none"}
    tools = {t.name for t in __import__("asyncio").run(mcp_server.mcp.list_tools())}
    assert {s["name"] for s in m["skills"]} <= tools
    json.dumps(copy.deepcopy(m))
