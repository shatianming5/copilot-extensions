"""hooks/claude-adapter.py maps Claude and Grok hook payloads onto the Copilot
payload hook_client and its case-sensitive guards expect."""
import importlib.util
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location(
    "claude_adapter", Path(__file__).resolve().parents[1] / "hooks" / "claude-adapter.py")
adapter = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(adapter)


def test_claude_tool_names_reach_the_guards_lowercased():
    p = adapter._map_payload({"session_id": "s", "cwd": "/w", "tool_name": "Write",
                              "tool_input": {"file_path": "/w/a"}})
    assert (p["sessionId"], p["toolName"], p["toolArgs"]) == ("s", "write", {"file_path": "/w/a"})
    assert adapter._map_payload({"tool_name": "MultiEdit"})["toolName"] == "edit"


def test_notebook_path_and_grok_payloads():
    n = adapter._map_payload({"tool_name": "NotebookEdit", "tool_input": {"notebook_path": "/w/n"}})
    assert (n["toolName"], n["toolArgs"]["path"]) == ("edit", "/w/n")
    g = adapter._map_payload({"sessionId": "g", "cwd": "/w", "toolName": "run_terminal_command",
                              "toolInput": {"command": "ls"}})
    assert (g["sessionId"], g["toolName"], g["toolArgs"]) == ("g", "bash", {"command": "ls"})


def test_late_async_post_tool_use_keeps_session_end_idle(tmp_path, monkeypatch):
    import json
    import time
    import pulse_sidecar
    monkeypatch.setattr(pulse_sidecar.Path, "home", lambda: tmp_path)
    status = tmp_path / ".claude" / "session-state" / "s" / "substatus.json"
    started = time.time() - 1  # this PostToolUse began before SessionEnd wrote
    pulse_sidecar.record({"session_id": "s"}, idle=True, intent="sessionEnd")
    pulse_sidecar.record({"session_id": "s"}, idle=False, started=started)
    assert json.loads(status.read_text())["idle"] is True
    pulse_sidecar.record({"session_id": "s"}, idle=False, started=time.time() + 1)  # resumed
    assert json.loads(status.read_text())["idle"] is False
    assert not list(status.parent.glob("*.tmp"))
