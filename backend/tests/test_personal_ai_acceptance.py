"""End-to-end acceptance tests for the locally implemented Threadline product.

Run from the repository root with:
    python -m unittest discover -s backend/tests -v

Each test gets its own temporary SQLite database. No test calls Token Factory,
WhatsApp, a calendar provider, a game, or any other external service.
"""

import asyncio
import datetime as dt
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app import api, config, db, main, mcp_connectors, worker, workflows


async def _idle_worker(stop_event):
    """Avoid filesystem watching/scheduled side effects in isolated API tests."""
    await stop_event.wait()


def next_monthly_date(day):
    today = dt.date.today()
    if today.day > day:
        today = today.replace(day=1) + dt.timedelta(days=31)
    return today.replace(day=day).isoformat()


class ThreadlineAcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="threadline-test-")
        self.data_dir = Path(self.temp.name)
        self.import_dir = self.data_dir / "imports"
        self.patchers = [
            patch.object(db, "DATA_DIR", self.data_dir),
            patch.object(db, "DB_PATH", self.data_dir / "threadline.db"),
            patch.object(config, "DATA_DIR", self.data_dir),
            patch.object(config, "DB_PATH", self.data_dir / "threadline.db"),
            patch.object(config, "IMPORT_DIR", self.import_dir),
            patch.object(main, "IMPORT_DIR", self.import_dir),
            patch.object(worker, "IMPORT_DIR", self.import_dir),
            patch.object(main, "DEMO_MODE", False),
            patch.object(main, "background_worker", _idle_worker),
            patch.object(api, "DEMO_MODE", False),
            patch.object(api, "API_KEY", ""),
            patch.object(workflows, "DEMO_MODE", False),
            patch.object(workflows, "API_KEY", ""),
            patch.object(worker, "WATCH_IMPORTS", False),
            patch.object(worker, "DEMO_MODE", False),
            patch.object(mcp_connectors, "list_mcp_tools", side_effect=AssertionError("Tests must not contact an MCP server")),
        ]
        for item in self.patchers:
            item.start()
        self.client_context = TestClient(main.app)
        self.client = self.client_context.__enter__()

    def tearDown(self):
        self.client_context.__exit__(None, None, None)
        for item in reversed(self.patchers):
            item.stop()
        self.temp.cleanup()

    def post_chat(self, message, session_id=None, request_id=None):
        body = {"message": message}
        if session_id:
            body["session_id"] = session_id
        if request_id:
            body["request_id"] = request_id
        response = self.client.post("/api/live/chat", json=body)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_health_and_local_source_memory_pipeline(self):
        health = self.client.get("/api/health").json()
        self.assertTrue(health["ok"])
        self.assertFalse(health["api_key_configured"])

        note = "I promised to send the project report by Friday. Waiting for Dana to send the estimate."
        first = self.client.post("/api/sources/text", json={"filename": "work.txt", "text": note})
        self.assertEqual(first.status_code, 200, first.text)
        source_id = first.json()["id"]
        duplicate = self.client.post("/api/sources/text", json={"filename": "copy.txt", "text": note})
        self.assertEqual(duplicate.status_code, 200, duplicate.text)
        self.assertFalse(duplicate.json()["created"])

        scan = self.client.post("/api/skills/commitment-scan/run")
        self.assertEqual(scan.status_code, 200, scan.text)
        self.assertEqual(scan.json()["mode"], "Local-only extraction")
        self.assertGreaterEqual(scan.json()["added"], 1)
        loops = self.client.get("/api/loops?status=open").json()
        self.assertTrue(any(item["source_id"] == source_id and item["evidence"] for item in loops))
        self.assertEqual(self.client.get("/api/egress").json(), [])

        deleted = self.client.delete(f"/api/sources/{source_id}")
        self.assertEqual(deleted.status_code, 200, deleted.text)
        self.assertFalse(any(item.get("source_id") == source_id for item in self.client.get("/api/loops?status=all").json()))

    def test_chat_read_write_delete_dedupe_and_persistent_history(self):
        asked = self.post_chat("when do i need to go on walk", request_id="walk-question-001")
        self.assertIn("couldn't find a saved walk", asked["reply"].casefold())
        self.assertEqual(self.client.get("/api/loops?status=open").json(), [])
        followup = self.post_chat("when will i go??", asked["session_id"], "walk-followup-01")
        self.assertIn("couldn't find a saved walk", followup["reply"].casefold())
        self.assertEqual(self.client.get("/api/loops?status=open").json(), [])

        saved = self.post_chat("Remember my walk every Friday", asked["session_id"], "save-walk-0001")
        self.assertEqual(saved["action_executed"]["type"], "loop_created")
        self.assertTrue(saved["action_executed"]["created"])
        loop_rows = self.client.get("/api/loops?status=open").json()
        self.assertEqual(len(loop_rows), 1)
        self.assertIsNotNone(loop_rows[0]["due_at"])

        replay = self.post_chat("Remember my walk every Friday", asked["session_id"], "save-walk-0001")
        self.assertTrue(replay["replayed"])
        self.assertEqual(len(self.client.get("/api/loops?status=open").json()), 1)

        when = self.post_chat("When will I go?", asked["session_id"], "walk-when-0001")
        self.assertIn(loop_rows[0]["due_at"], when["reply"])
        self.assertEqual(len(self.client.get("/api/loops?status=open").json()), 1)

        removed = self.post_chat("Delete my walk", asked["session_id"], "delete-walk-0001")
        self.assertIn("deleted", removed["reply"].casefold())
        self.assertEqual(self.client.get("/api/loops?status=open").json(), [])

        history = self.client.get(f"/api/live/sessions/{asked['session_id']}")
        self.assertEqual(history.status_code, 200, history.text)
        self.assertGreaterEqual(len(history.json()["messages"]), 10)
        self.assertEqual(self.client.get("/api/export").status_code, 200)
        sessions = self.client.get("/api/live/sessions").json()
        self.assertTrue(any(item["id"] == asked["session_id"] for item in sessions))

        cricket = self.post_chat("add 15th of everymonth i go cricket", asked["session_id"], "cricket-monthly-01")
        self.assertEqual(cricket["action_executed"]["type"], "loop_created")
        self.assertEqual(cricket["action_executed"]["recurrence_rule"], "FREQ=MONTHLY;BYMONTHDAY=15")
        due_at = cricket["action_executed"]["due_at"]
        self.assertTrue(due_at)
        cricket_when = self.post_chat("when do i go cricket?", asked["session_id"], "cricket-when-001")
        self.assertIn(due_at, cricket_when["reply"])
        removed_cricket = self.post_chat("delete the go", asked["session_id"], "cricket-delete-01")
        self.assertEqual(removed_cricket["action_executed"]["deleted_count"], 1)
        self.assertEqual(self.client.get("/api/loops?status=open").json(), [])

    def test_question_cannot_become_a_false_commitment_and_missing_integrations_fail_closed(self):
        for message, expected in [
            ("When do I need to go for a walk?", "walk"),
            ("when will i go to walk?", "walk"),
            ("Send a WhatsApp message to my brother", "messaging"),
            ("Add this to Google Calendar", "calendar"),
            ("Play chess for me", "game or desktop control"),
        ]:
            result = self.post_chat(message)
            self.assertIn(expected, result["reply"].casefold())
            self.assertEqual(self.client.get("/api/loops?status=open").json(), [])
        self.assertEqual(self.client.get("/api/egress").json(), [])
        self.assertEqual(self.client.get("/api/connectors/all_tools").json()["total_tools"], 9)

    def test_local_skills_policy_controls_approval_and_undo(self):
        skills = self.client.get("/api/skills").json()
        self.assertTrue(any(item["id"] == "commitment-scan" for item in skills))
        skill = next(item for item in skills if item["id"] == "commitment-scan")
        updated = self.client.put(f"/api/skills/{skill['id']}", json={
            "name": skill["name"], "description": skill["description"],
            "instructions": skill["instructions"] + " Keep source evidence.", "enabled": True,
        })
        self.assertEqual(updated.status_code, 200, updated.text)

        self.client.put("/api/policies/create_reminder", json={"autonomy_level": 0})
        denied = self.client.post("/api/actions", json={"action_type": "create_reminder", "title": "Walk"})
        self.assertEqual(denied.status_code, 403)
        policy = self.client.put("/api/policies/create_reminder", json={"autonomy_level": 1})
        self.assertEqual(policy.status_code, 200, policy.text)
        self.assertEqual(policy.json()["policy"]["autonomy_level"], 1)

        proposed = self.client.post("/api/actions", json={
            "action_type": "create_reminder", "title": "Go for a walk", "payload": {"due_at": "2026-10-31"}
        })
        self.assertEqual(proposed.status_code, 200, proposed.text)
        self.assertEqual(proposed.json()["status"], "pending")
        approved = self.client.post(f"/api/actions/{proposed.json()['id']}/decision", json={"decision": "approve"})
        self.assertEqual(approved.status_code, 200, approved.text)
        self.assertIsNotNone(approved.json()["result"]["reminder_id"])
        self.assertGreaterEqual(next(p for p in self.client.get("/api/policies").json()
                                     if p["action_type"] == "create_reminder")["approved_count"], 1)
        self.assertEqual(len(self.client.get("/api/reminders").json()), 1)
        undone = self.client.post(f"/api/actions/{proposed.json()['id']}/undo")
        self.assertEqual(undone.status_code, 200, undone.text)
        self.assertEqual(self.client.get("/api/reminders").json(), [])

        self.client.put("/api/policies/create_reminder", json={"autonomy_level": 2})
        paused = self.client.put("/api/autonomy", json={"enabled": False})
        self.assertFalse(paused.json()["enabled"])
        still_queued = self.client.post("/api/actions", json={
            "action_type": "create_reminder", "title": "Review notes", "payload": {}
        })
        self.assertEqual(still_queued.json()["status"], "pending")
        self.assertIn("paused", still_queued.json()["reason"].casefold())

    def test_calendar_export_is_local_and_email_is_only_a_draft(self):
        self.client.put("/api/policies/calendar_export", json={"autonomy_level": 1})
        event = self.client.post("/api/actions", json={
            "action_type": "calendar_export", "title": "Walk", "payload": {"due_at": "2026-11-01"}
        }).json()
        self.assertEqual(event["status"], "pending")
        result = self.client.post(f"/api/actions/{event['id']}/decision", json={"decision": "approve"}).json()
        self.assertIn("BEGIN:VCALENDAR", result["result"]["content"])
        self.assertEqual(self.client.get("/api/reminders").json(), [])

        draft = self.post_chat("Draft an email to Alex about the meeting")
        self.assertEqual(draft["action_executed"]["type"], "draft_created")
        self.assertIn("Action Queue", draft["reply"])
        self.assertEqual(len(self.client.get("/api/egress").json()), 0)

    def test_workflow_templates_validate_simulate_and_require_write_approval(self):
        templates = self.client.get("/api/workflows/templates").json()
        self.assertTrue({"daily-reset", "follow-up-draft", "commitment-scan"}.issubset({x["id"] for x in templates}))
        simulation = self.client.post("/api/workflows/simulate", json={"workflow_id": "daily-reset", "inputs": {}})
        self.assertEqual(simulation.status_code, 200, simulation.text)
        self.assertTrue(simulation.json()["dry_run"])

        run = self.client.post("/api/workflows/runs", json={
            "workflow_id": "daily-reset", "inputs": {}, "idempotency_key": "daily-reset-test-0001"
        })
        self.assertEqual(run.status_code, 200, run.text)
        self.assertEqual(run.json()["status"], "completed")
        replay = self.client.post("/api/workflows/runs", json={
            "workflow_id": "daily-reset", "inputs": {}, "idempotency_key": "daily-reset-test-0001"
        })
        self.assertEqual(replay.json()["id"], run.json()["id"])

        needs_approval = self.client.post("/api/workflows/runs", json={"workflow_id": "commitment-scan", "inputs": {}})
        self.assertEqual(needs_approval.status_code, 428)
        no_unknown_code = self.client.post("/api/workflows/validate", json={"spec": {
            "id": "unsafe-code", "version": 1,
            "nodes": [{"id": "run", "type": "tool", "tool": "python.exec", "args": {}}],
        }, "inputs": {}})
        self.assertEqual(no_unknown_code.status_code, 200)
        self.assertFalse(no_unknown_code.json()["valid"])
        self.assertIn("unregistered tool", " ".join(no_unknown_code.json()["errors"]).casefold())

    def test_mcp_never_persists_raw_credentials_or_calls_unverified_tools(self):
        raw_credential = self.client.post("/api/connectors", json={
            "name": "unsafe-test", "display_name": "Unsafe Test MCP", "kind": "mcp_streamable_http",
            "description": "A deliberately invalid test connector", "config": {
                "url": "https://example.invalid/mcp", "headers_env": {"Authorization": "bearer-real-secret"}
            },
        })
        self.assertEqual(raw_credential.status_code, 422)
        connectors = self.client.get("/api/connectors").json()
        self.assertTrue(all(item["status"] != "connected" for item in connectors))
        self.assertNotIn("bearer-real-secret", str(connectors))

        unconfirmed = self.client.post("/api/connectors/call_tool", json={
            "tool_name": "unknown.send", "args": {}, "confirmed": False,
        })
        self.assertIn(unconfirmed.status_code, {404, 428})
        self.assertEqual(self.client.get("/api/egress").json(), [])
        catalog = self.client.get("/api/connectors/all_tools").json()["tools"]
        self.assertGreater(len([tool for tool in catalog if tool["category"] == "built_in"]), 0)
        self.assertEqual(len([tool for tool in catalog if tool["category"] == "mcp_connector" and tool["enabled"]]), 0)
        configured = self.client.get("/api/connectors").json()
        self.assertTrue(all(item["status"] != "connected" for item in configured))

    def test_guided_behavior_capture_masks_secret_and_builds_a_reviewable_trace(self):
        started = self.client.post("/api/apprenticeship/start", json={
            "title": "Sample calendar workflow", "process_name": "synthetic", "window_title": "Synthetic demo"
        })
        self.assertEqual(started.status_code, 200, started.text)
        trace_id = started.json()["trace_id"]
        event = self.client.post("/api/apprenticeship/record_event", json={
            "trace_id": trace_id, "event_type": "type", "target_role": "password",
            "target_name": "password field", "value": "never-store-this-secret",
        })
        self.assertEqual(event.status_code, 200, event.text)
        with db.connect() as con:
            trace = con.execute("SELECT events FROM apprenticeship_traces WHERE id=?", (trace_id,)).fetchone()
        self.assertIn("[MASKED_CREDENTIAL]", trace["events"])
        self.assertNotIn("never-store-this-secret", trace["events"])
        stopped = self.client.post("/api/apprenticeship/stop", json={"trace_id": trace_id})
        self.assertTrue(stopped.json()["stopped"])
        synthesized = self.client.post("/api/apprenticeship/synthesize", json={
            "trace_id": trace_id, "workflow_name": "Masked demo skill"
        })
        self.assertEqual(synthesized.status_code, 200, synthesized.text)
        self.assertTrue(synthesized.json()["synthesized"])
        self.assertNotIn("never-store-this-secret", str(synthesized.json()))
        validation = self.client.post("/api/workflows/validate", json={
            "spec": synthesized.json()["spec"], "inputs": {}
        })
        self.assertTrue(validation.json()["valid"], validation.text)

    def test_scam_triage_family_verification_and_export_privacy(self):
        scam = self.client.post("/api/scam/check", json={
            "message": "Urgent: your account will close today. Click this link and send your password now."
        })
        self.assertEqual(scam.status_code, 200, scam.text)
        check_id = scam.json().get("id") or scam.json().get("check_id")
        self.assertTrue(scam.json().get("signals"))
        if check_id:
            self.assertEqual(self.client.delete(f"/api/scam/checks/{check_id}").status_code, 200)

        member = self.client.post("/api/family", json={
            "display_name": "Sample Contact", "relationship": "family", "verification_phrase": "private phrase sample"
        })
        self.assertEqual(member.status_code, 200, member.text)
        data = member.json()
        self.assertNotIn("verification_phrase", str(data))
        verified = self.client.post("/api/family/verify", json={
            "member_id": data["id"], "verification_phrase": "private phrase sample"
        })
        self.assertTrue(verified.json()["verified"])
        rejected = self.client.post("/api/family/verify", json={
            "member_id": data["id"], "verification_phrase": "wrong phrase"
        })
        self.assertFalse(rejected.json()["verified"])

        exported = self.client.get("/api/export").json()
        self.assertIn("chat_sessions", exported)
        self.assertIn("chat_messages", exported)
        self.assertNotIn("private phrase sample", str(exported))

    def test_public_demo_mode_blocks_real_user_ingest_and_planner_requests(self):
        with patch.object(api, "DEMO_MODE", True), patch.object(workflows, "DEMO_MODE", True):
            imported = self.client.post("/api/sources/text", json={"filename": "personal.txt", "text": "Private user data"})
            self.assertEqual(imported.status_code, 403)
            compile_preview = self.client.post("/api/workflows/compile/preview", json={
                "request": "Create a workflow for a sample task", "name": "Sample workflow", "save_as_skill": True,
            })
            self.assertEqual(compile_preview.status_code, 403)
        self.assertEqual(self.client.get("/api/sources").json(), [])
        self.assertEqual(self.client.get("/api/egress").json(), [])

    def test_chat_workflow_request_never_claims_success_without_token_factory(self):
        result = self.post_chat("Create a workflow named weekly prep to review my tasks")
        self.assertIn("Token Factory is not configured", result["reply"])
        self.assertIsNone(result["action_executed"])
        self.assertEqual(self.client.get("/api/egress").json(), [])

    def test_contextual_save_confirmation_recovers_prior_walk_statement(self):
        ungrounded = self.post_chat("save it", request_id="save-without-context")
        self.assertEqual(ungrounded["action_executed"]["type"], "capture_needs_detail")
        ungrounded_yes = self.post_chat("yes", request_id="yes-without-context")
        self.assertEqual(ungrounded_yes["action_executed"]["type"], "capture_needs_detail")
        self.assertEqual(self.client.get("/api/loops?status=open").json(), [])

        initial = self.post_chat("i will go on walk every 9th oof month", request_id="walk-statement-0001")
        self.assertIsNone(initial["action_executed"])
        self.assertEqual(self.client.get("/api/loops?status=open").json(), [])
        confirmed = self.post_chat("yes", initial["session_id"], "walk-confirm-0001")
        action = confirmed["action_executed"]
        self.assertEqual(action["type"], "loop_created")
        self.assertEqual(action["title"], "Go on walk")
        self.assertEqual(action["recurrence_rule"], "FREQ=MONTHLY;BYMONTHDAY=9")
        self.assertTrue(action["due_at"])

        repeated = self.post_chat("save it", initial["session_id"], "walk-confirm-repeat")
        self.assertEqual(repeated["action_executed"]["type"], "loop_created")
        self.assertFalse(repeated["action_executed"]["created"])
        self.assertEqual(len(self.client.get("/api/loops?status=open").json()), 1)

        next_walk = self.post_chat("When is my next walk?", initial["session_id"], "walk-next-0001")
        self.assertIn(action["due_at"], next_walk["reply"])
        saved = self.client.get("/api/loops?status=open").json()[0]
        self.assertIn("i will go on walk", saved["evidence"][0]["quote"].casefold())

        for day, confirmation, request_id in [
            (10, "yes do it", "walk-confirm-do-it"),
            (11, "do it", "walk-confirm-short-do"),
        ]:
            statement = self.post_chat(f"i will go to walk on every {day}th of month")
            confirmation_result = self.post_chat(confirmation, statement["session_id"], request_id)
            captured = confirmation_result["action_executed"]
            self.assertEqual(captured["type"], "loop_created")
            self.assertEqual(captured["recurrence_rule"], f"FREQ=MONTHLY;BYMONTHDAY={day}")

    def test_change_monthly_schedule_updates_existing_loop_instead_of_creating_one(self):
        offer = self.post_chat("i will go on walk on 15 every month")
        saved = self.post_chat("yes", offer["session_id"])
        original = saved["action_executed"]
        self.assertEqual(original["recurrence_rule"], "FREQ=MONTHLY;BYMONTHDAY=15")

        lookup = self.post_chat("when will i go on walk?", offer["session_id"])
        self.assertIn(original["due_at"], lookup["reply"])
        self.assertTrue(original["due_at"].startswith(next_monthly_date(15)), original["due_at"])
        changed = self.post_chat("change 15 to 20", offer["session_id"])
        result = changed["action_executed"]
        self.assertEqual(result["type"], "loop_updated")
        self.assertEqual(result["loop_id"], original["loop_id"])
        self.assertEqual(result["recurrence_rule"], "FREQ=MONTHLY;BYMONTHDAY=20")
        loops = self.client.get("/api/loops?status=open").json()
        self.assertEqual(len(loops), 1)
        self.assertEqual(loops[0]["id"], original["loop_id"])
        self.assertEqual(loops[0]["title"], original["title"])
        self.assertEqual(loops[0]["due_at"], result["due_at"])
        self.assertIn("change 15 to 20", loops[0]["evidence"][-1]["quote"].casefold())

        # Follow-up edits using "it" and a recurrence phrase keep targeting the same loop.
        second_change = self.post_chat("change it to every 22nd", offer["session_id"])
        self.assertEqual(second_change["action_executed"]["type"], "loop_updated")
        self.assertEqual(second_change["action_executed"]["loop_id"], original["loop_id"])
        self.assertEqual(second_change["action_executed"]["recurrence_rule"], "FREQ=MONTHLY;BYMONTHDAY=22")
        self.assertEqual(len(self.client.get("/api/loops?status=open").json()), 1)

    def test_ambiguous_change_is_clarified_and_never_becomes_a_new_loop(self):
        with db.connect() as con:
            for loop_id, title in [("walk-15", "Go on walk"), ("meeting-15", "Team meeting")]:
                con.execute(
                    "INSERT INTO loops(id,title,detail,kind,status,due_at,confidence,evidence,created_at,updated_at,recurrence_rule) "
                    "VALUES(?,?,?,'appointment','open','2026-11-15',0.9,'[]','2026-10-30','2026-10-30','FREQ=MONTHLY;BYMONTHDAY=15')",
                    (loop_id, title, "Repeats monthly on day 15."),
                )
        result = self.post_chat("change 15 to 20", request_id="ambiguous-change-001")
        self.assertEqual(result["action_executed"]["type"], "loop_update_needs_detail")
        self.assertEqual(len(self.client.get("/api/loops?status=open").json()), 2)

    def test_universal_tool_runner_requires_user_approval_for_mutating_local_tools(self):
        read = self.client.post("/api/connectors/call_tool", json={
            "tool_name": "memory.open_loops", "args": {}, "source_caller": "live_assistant", "confirmed": True,
        })
        self.assertEqual(read.status_code, 200, read.text)
        write_without_confirmation = self.client.post("/api/connectors/call_tool", json={
            "tool_name": "skill.scan_local", "args": {"skill_id": "commitment-scan"},
            "source_caller": "live_assistant", "confirmed": False,
        })
        self.assertEqual(write_without_confirmation.status_code, 428)

    def test_quoted_pronoun_title_can_be_deleted_without_weakening_ambiguous_delete_safety(self):
        with db.connect() as con:
            con.execute(
                "INSERT INTO loops(id,title,detail,kind,status,confidence,evidence,created_at,updated_at) "
                "VALUES('bad-it-loop','It','Erroneous title','task','open',0.9,'[]','2026-10-30','2026-10-30')"
            )
        ambiguous = self.post_chat("delete it", request_id="ambiguous-it-delete")
        self.assertEqual(ambiguous["action_executed"]["type"], "loop_delete_needs_title")
        self.assertEqual(len(self.client.get("/api/loops?status=open").json()), 1)
        exact = self.post_chat("delete 'It'", request_id="exact-quoted-it-delete")
        self.assertEqual(exact["action_executed"]["type"], "loop_deleted")
        self.assertEqual(self.client.get("/api/loops?status=open").json(), [])

    def test_single_message_workflow_request_creates_a_preview_without_model_egress(self):
        with patch.object(workflows, "API_KEY", "test-only-configured-key"):
            result = self.post_chat("Create a workflow named weekly prep to review my tasks")
        self.assertEqual(result["action_executed"]["type"], "workflow_compile_preview")
        preview = result["action_executed"]
        self.assertTrue(preview["preview_id"])
        self.assertIn("weekly prep", preview["payload"].casefold())
        self.assertEqual(self.client.get("/api/egress").json(), [])

    def test_local_import_watcher_persists_new_file_while_worker_runs(self):
        self.import_dir.mkdir(parents=True, exist_ok=True)
        (self.import_dir / "worker-note.txt").write_text(
            "I promised to send the updated outline by Friday.", encoding="utf-8"
        )

        async def run_one_worker_cycle():
            stop = asyncio.Event()
            task = asyncio.create_task(worker.background_worker(stop))
            await asyncio.sleep(0.15)
            stop.set()
            await asyncio.wait_for(task, timeout=2)

        with patch.object(worker, "WATCH_IMPORTS", True):
            asyncio.run(run_one_worker_cycle())
        sources = self.client.get("/api/sources").json()
        imported = next(item for item in sources if item["filename"] == "worker-note.txt")
        self.assertEqual(imported["origin"], "folder")


if __name__ == "__main__":
    unittest.main(verbosity=2)
