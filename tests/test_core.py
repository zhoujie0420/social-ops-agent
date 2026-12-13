#!/usr/bin/env python3
"""Zero-dependency unittest suite covering guardrails, state_db, notifier, router, and Demo HTTP APIs."""

from __future__ import annotations

import io
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zipfile
from http.server import ThreadingHTTPServer
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core import assets, auth, branding, guardrails, licensing, mcp_server, metrics_import, notifier, overseas_publishers, plugins, publisher, render_queue, renderer, router, scheduler, state_db, workspaces  # noqa: E402
from web import server  # noqa: E402


class TestGuardrails(unittest.TestCase):
    def test_x_guardrails(self) -> None:
        ok = guardrails.check_content(
            platform="x",
            body="real yields above 3% make high-beta leverage fragile into wednesday.",
        )
        self.assertTrue(ok["passed"], ok)

        bad_tag = guardrails.check_content(platform="x", body="Markets moving fast #Crypto")
        self.assertFalse(bad_tag["passed"])

        bad_bot = guardrails.check_content(
            platform="x",
            body="Agreed, watching closely.",
            target_handle="@watcherguru",
            is_reply=True,
        )
        self.assertFalse(bad_bot["passed"])

    def test_xiaohongshu_guardrails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db_path = Path(td) / "xhs_empty.db"
            bad = guardrails.check_content(
                platform="xiaohongshu",
                title="用Agent自动化Workflow",
                body="今天分享一个实用经验。",
                db_path=db_path,
            )
            self.assertFalse(bad["passed"])

            good = guardrails.check_content(
                platform="xiaohongshu",
                title="下班后让AI帮我想个理由",
                body="晚上下班实在太累，花了5分钟让它帮我想了一段发给同事的话，语气很自然。",
                format_id="life_comic",
                db_path=db_path,
            )
            self.assertTrue(good["passed"], good)

    def test_douyin_guardrails(self) -> None:
        bad_divert = guardrails.check_content(
            platform="douyin",
            title="去小红书找我领资料 #AI #AIGC #AI新星计划 #抖音前沿科技首发计划",
            body="欢迎来看",
        )
        self.assertFalse(bad_divert["passed"])

        missing_tag = guardrails.check_content(
            platform="douyin",
            title="普通人怎么用AI省时间 #AI",
            body="普通人用手机就能试",
        )
        self.assertTrue(missing_tag["passed"])
        self.assertTrue(missing_tag["warnings"])


class TestStateDbCalendarAndExport(unittest.TestCase):
    def test_calendar_crud_attribution_and_export(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db_path = Path(td) / "test_state.db"

            sched = state_db.schedule_content_item(
                platform="xiaohongshu",
                title="周末用AI整理一周账单的真实体验",
                scheduled_date="2026-12-18",
                format_id="honest_review",
                notes="周末生活向",
                db_path=db_path,
            )
            self.assertEqual(sched["status"], "scheduled")
            self.assertEqual(sched["date_key"], "2026-12-18")

            pub = state_db.mark_published(
                platform="douyin",
                external_id="dy_test_01",
                title="30秒实测本地自动化工具 #AI #AIGC #AI新星计划 #抖音前沿科技首发计划",
                format_id="v3_short_video",
                db_path=db_path,
            )
            self.assertTrue(pub["ok"])

            dec_items = state_db.list_calendar_items(month="2026-12", db_path=db_path)
            self.assertTrue(any(it["id"] == sched["id"] for it in dec_items))

            xhs_items = state_db.list_calendar_items(platform="xiaohongshu", db_path=db_path)
            self.assertEqual(len(xhs_items), 1)

            # Scheduled items must NOT pollute attribution or XHS cooldown before publishing
            attr_before = state_db.get_attribution(platform="xiaohongshu", db_path=db_path)
            self.assertEqual(attr_before["formats"], [])
            self.assertEqual(attr_before["active_cooldowns"]["xiaohongshu"]["last_2_formats"], [])

            # Reschedule & edit calendar item inline, plus manual metrics update
            edited = state_db.update_content_item(
                sched["id"],
                title="改期后的周末AI账单复盘",
                scheduled_date="2026-12-22",
                format_id="life_comic",
                status="published",
                views=680,
                likes=24,
                comments=5,
                saves=19,
                db_path=db_path,
            )
            self.assertIsNotNone(edited)
            self.assertEqual(edited["date_key"], "2026-12-22")
            self.assertEqual(edited["title"], "改期后的周末AI账单复盘")
            self.assertEqual(edited["views"], 680)
            self.assertEqual(edited["saves"], 19)

            after_pub = state_db.list_calendar_items(platform="xiaohongshu", db_path=db_path)
            self.assertEqual(after_pub[0]["status"], "published")

            attr = state_db.get_attribution(db_path=db_path)
            self.assertGreaterEqual(len(attr["formats"]), 2)
            self.assertIn("life_comic", attr["active_cooldowns"]["xiaohongshu"]["last_2_formats"])

            fname_md, ctype_md, md_body = state_db.export_report(fmt="md", db_path=db_path)
            self.assertEqual(fname_md, "social-ops-report.md")
            self.assertIn("text/markdown", ctype_md)
            self.assertIn("改期后的周末AI账单复盘", md_body)

            fname_csv, ctype_csv, csv_body = state_db.export_report(fmt="csv", db_path=db_path)
            self.assertEqual(fname_csv, "social-ops-report.csv")
            self.assertIn("text/csv", ctype_csv)
            self.assertTrue(csv_body.startswith("\ufeffDate,Platform,Status,Format,Title"))

            _, _, scoped_md = state_db.export_report(
                fmt="md", start_date="2026-12-01", end_date="2026-12-31", db_path=db_path
            )
            self.assertIn("2026-12-01 to 2026-12-31", scoped_md)
            self.assertIn("改期后的周末AI账单复盘", scoped_md)

            _, _, empty_csv = state_db.export_report(
                fmt="csv", start_date="2027-01-01", end_date="2027-01-31", db_path=db_path
            )
            self.assertEqual(len(empty_csv.strip().splitlines()), 1)

            trend = state_db.get_trend_series(days=14, db_path=db_path)
            self.assertEqual(trend["days"], 14)
            self.assertEqual(len(trend["series"]), 14)
            self.assertGreaterEqual(trend["recent_7d_views"], 0)

            deleted = state_db.delete_content_item(sched["id"], db_path=db_path)
            self.assertTrue(deleted)
            self.assertEqual(state_db.list_calendar_items(platform="xiaohongshu", db_path=db_path), [])


class TestNotifierConfig(unittest.TestCase):
    def test_save_preserves_blank_secret_and_dry_run(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_cfg = Path(td) / "accounts.local.yaml"
            tmp_db = Path(td) / "notify_test.db"
            orig_path = notifier.LOCAL_CONFIG_PATH
            orig_db = state_db.DEFAULT_DB_PATH
            notifier.LOCAL_CONFIG_PATH = tmp_cfg
            state_db.DEFAULT_DB_PATH = tmp_db
            try:
                notifier.save_notification_config(
                    enabled=True,
                    feishu_webhook="https://example.invalid/hook/unit1234",
                )
                notifier.save_notification_config(enabled=False, feishu_webhook="")
                parsed = notifier._parse_notification_yaml(tmp_cfg)
                self.assertFalse(parsed["enabled"])
                self.assertEqual(
                    parsed["channels"]["feishu"]["webhook_url"],
                    "https://example.invalid/hook/unit1234",
                )

                res = notifier.send_notification("Unit Test Title", "Unit Test Body", dry_run=True, channel="feishu")
                self.assertTrue(res["dry_run"])
                self.assertEqual(res["channel_filter"], "feishu")
                self.assertIn("feishu#1", res["configured_channels"])

                # Targeting unconfigured channel returns empty results
                res_empty = notifier.send_notification("Other", "Body", dry_run=True, channel="dingtalk")
                self.assertEqual(res_empty["results"], [])

                # When enabled=False and dry_run=False, live sends must be suppressed
                suppressed = notifier.send_notification("Disabled Test", "Should skip", dry_run=False)
                self.assertTrue(suppressed.get("skipped_disabled"))
                self.assertFalse(suppressed["results"][0]["ok"])

                # Clearing a channel removes its stored webhook cleanly
                notifier.save_notification_config(clear_channels=["feishu"])
                parsed_after_clear = notifier._parse_notification_yaml(tmp_cfg)
                self.assertEqual(parsed_after_clear["channels"]["feishu"]["webhook_url"], "")

                # Also verify router LLM API key clear_key works
                orig_llm_cfg = router.LOCAL_CONFIG_PATH
                router.LOCAL_CONFIG_PATH = tmp_cfg
                try:
                    st1 = router.save_llm_config(provider_preset="deepseek", api_key="test-unit-token-9999")
                    self.assertTrue(st1["configured"])
                    st2 = router.save_llm_config(provider_preset="deepseek", clear_key=True)
                    self.assertFalse(st2["configured"])
                finally:
                    router.LOCAL_CONFIG_PATH = orig_llm_cfg

                logs = state_db.list_notification_logs(db_path=tmp_db)
                self.assertEqual(len(logs), 2)
                self.assertEqual(logs[0]["status"], "skipped")
                self.assertEqual(logs[1]["channel"], "feishu#1")
                self.assertEqual(logs[1]["status"], "dry_run")
                self.assertNotIn("example.invalid", json.dumps(logs))
            finally:
                notifier.LOCAL_CONFIG_PATH = orig_path
                state_db.DEFAULT_DB_PATH = orig_db


class TestRouterBriefAndImport(unittest.TestCase):
    def test_build_brief_and_import_markdown_json(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            rt = Path(td) / "runtime"
            tasks_dir = rt / "tasks"
            db_path = rt / "state.db"

            orig_rt = router.RUNTIME_DIR
            orig_tasks = router.TASKS_DIR
            orig_sdb_rt = state_db.RUNTIME_DIR
            orig_db = state_db.DEFAULT_DB_PATH
            router.RUNTIME_DIR = rt
            router.TASKS_DIR = tasks_dir
            state_db.RUNTIME_DIR = rt
            state_db.DEFAULT_DB_PATH = db_path
            try:
                brief = router.build_multiplatform_brief(
                    topic="个人创作者如何低成本落地本地自动化",
                    angle="强调本地零封号风险",
                    platforms=["x", "xiaohongshu"],
                )
                task_id = brief["task_id"]
                self.assertTrue((tasks_dir / f"{task_id}.json").is_file())
                self.assertIn("个人创作者如何低成本落地本地自动化", brief["prompt_md"])

                fenced = """Here is your bundle:
```json
{
  "x": {
    "main_post": "Running local browser sessions keeps creator workflows predictable without fragile unofficial APIs.",
    "card_headline": "Local Creator Workflows",
    "card_metrics": [
      {"label": "BAN RISK", "tag": "Safety", "value": "Low", "sub": "Real browser profile"}
    ],
    "reply_angle": "What manual step eats most of your week?"
  },
  "xiaohongshu": {
    "format_id": "life_comic",
    "title": "下班后省出半小时的整理小习惯",
    "body": "以前每天下班还要整理半小时素材，昨晚试着用模板把流程顺了一遍，五分钟就收工喝奶茶去了。",
    "hashtags": ["#普通人用AI", "#效率日常"],
    "slide_outline": ["下班省出半小时", "别再用一套写法硬凑"]
  }
}
```"""
                imported = router.import_agent_result(task_id, fenced)
                self.assertTrue(imported["compliance"]["all_passed"], imported["compliance"])

                dirty_bundle = json.dumps(
                    {
                        "x": {
                            "main_post": "Real yields stay sticky #Macro https://example.com",
                            "card_headline": "Yields #Macro",
                            "card_metrics": [],
                            "reply_angle": "What next?",
                        },
                        "xiaohongshu": {
                            "format_id": "life_comic",
                            "title": "我把出片写成Skill！！",
                            "body": "本质上来说真的很省心！！",
                            "hashtags": ["#普通人用AI"],
                            "slide_outline": ["第一步"],
                        },
                        "douyin": {
                            "title": "普通人实测AI 去小红书",
                            "hook_2s": "今天测试实操，记得加微信领资料",
                            "debate_cta": "评论区扣1你选哪边？",
                            "beats": [{"id": "01", "headline": "去小红书看对比", "narration": "三十秒搞定，加微信看教程"}],
                        },
                    },
                    ensure_ascii=False,
                )
                dirty_imported = router.import_agent_result(task_id, dirty_bundle)
                self.assertFalse(dirty_imported["compliance"]["all_passed"])

                fixed = router.autofix_task_bundle(task_id)
                self.assertIn("xiaohongshu", fixed.get("autofix_changes", {}))
                self.assertIn("douyin", fixed.get("autofix_changes", {}))
                self.assertNotIn("#Macro", fixed["bundle"]["x"]["card_headline"])
                self.assertNotIn("加微信", fixed["bundle"]["douyin"]["beats"][0]["narration"])
                self.assertNotIn("加微信", fixed["bundle"]["douyin"]["hook_2s"])
                self.assertTrue(fixed["compliance"]["all_passed"], fixed["compliance"])

                workspaces.save_preset("Editorial Card", "x", {"card_style": "editorial_paper", "desk_note": "Preset Note"})
                workspaces.save_preset("Dark Memo", "xiaohongshu", {"format_id": "memo_dark", "hashtags": "#品牌种草 #普通人用AI"})
                styled = router.apply_presets_to_task(task_id, x_preset="Editorial Card", xhs_preset="Dark Memo")
                self.assertEqual(styled["bundle"]["x"]["card_style"], "editorial_paper")
                self.assertEqual(styled["bundle"]["xiaohongshu"]["format_id"], "memo_dark")

                disp = router.dispatch_task_to_studios(task_id)
                self.assertTrue(disp["ok"])
                x_saved = json.loads((rt / "x" / "current_draft.json").read_text(encoding="utf-8"))
                self.assertEqual(x_saved["card_style"], "editorial_paper")
                xhs_saved = json.loads((rt / "xiaohongshu" / "current_draft.json").read_text(encoding="utf-8"))
                self.assertEqual(xhs_saved["format_id"], "memo_dark")

                # Verify Studio draft version history snapshot, side-by-side diff, and rollback for X and XHS
                router.save_x_draft_files({"main_post": "Revision 2 post", "card_headline": "Rev 2", "card_style": "clean_saas"})
                x_hist = router.list_draft_history("x")
                self.assertEqual(len(x_hist), 1)
                x_diff = router.diff_draft_version("x", x_hist[0]["version_id"])
                self.assertTrue(x_diff["ok"])
                self.assertGreaterEqual(x_diff["changed_count"], 2)
                rb_x = router.rollback_draft("x", x_hist[0]["version_id"])
                self.assertTrue(rb_x["ok"])
                self.assertEqual(rb_x["draft"]["card_style"], "editorial_paper")

                router.save_xhs_draft_files({"format_id": "life_comic", "title": "第二版标题", "body": "第二版正文"})
                xhs_hist = router.list_draft_history("xiaohongshu")
                self.assertEqual(len(xhs_hist), 1)
                xhs_diff = router.diff_draft_version("xiaohongshu", xhs_hist[0]["version_id"])
                self.assertTrue(xhs_diff["ok"])
                self.assertGreaterEqual(xhs_diff["changed_count"], 2)
                rb_xhs = router.rollback_draft("xiaohongshu", xhs_hist[0]["version_id"])
                self.assertTrue(rb_xhs["ok"])
                self.assertEqual(rb_xhs["draft"]["format_id"], "memo_dark")

                sched_res = router.schedule_task_to_calendar(task_id, "2026-12-20")
                self.assertEqual(len(sched_res["created"]), 3)
                cal_dec20 = [it for it in state_db.list_calendar_items(db_path=db_path) if it["date_key"] == "2026-12-20"]
                self.assertEqual(len(cal_dec20), 3)

                del_res = router.delete_task(task_id)
                self.assertTrue(del_res["ok"])
                self.assertFalse((tasks_dir / f"{task_id}.json").exists())
            finally:
                router.RUNTIME_DIR = orig_rt
                router.TASKS_DIR = orig_tasks
                state_db.RUNTIME_DIR = orig_sdb_rt
                state_db.DEFAULT_DB_PATH = orig_db


class TestDemoServerHTTP(unittest.TestCase):
    def setUp(self) -> None:
        self._orig_demo = server.FORCE_DEMO_MODE
        self._orig_profile = server.DEMO_PROFILE
        server.FORCE_DEMO_MODE = True
        server.DEMO_PROFILE = "default"
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.WorkbenchHandler)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def tearDown(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        server.FORCE_DEMO_MODE = self._orig_demo
        server.DEMO_PROFILE = self._orig_profile

    def _get(self, path: str) -> tuple[int, dict[str, str], bytes]:
        with self.opener.open(f"http://127.0.0.1:{self.port}{path}", timeout=5) as resp:
            return resp.status, dict(resp.headers), resp.read()

    def test_demo_read_endpoints_and_write_lock(self) -> None:
        st_h, _, raw_h = self._get("/health")
        self.assertEqual(st_h, 200)
        hlth = json.loads(raw_h.decode("utf-8"))
        self.assertTrue(hlth["ok"])
        self.assertTrue(hlth["demo_mode"])
        self.assertEqual(hlth["demo_profile"], "default")

        st_pre, _, raw_pre = self._get("/api/presets")
        self.assertEqual(st_pre, 200)
        self.assertGreaterEqual(len(json.loads(raw_pre.decode("utf-8"))["presets"]), 1)

        req_af = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/compliance/autofix",
            data=json.dumps({"platform": "x", "body": "Macro note #Crypto https://example.com"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.opener.open(req_af, timeout=5) as resp_af:
            af_body = json.loads(resp_af.read().decode("utf-8"))
            self.assertTrue(af_body["compliance"]["passed"])

        st_ov, _, raw_ov = self._get("/api/overview")
        self.assertEqual(st_ov, 200)
        ov = json.loads(raw_ov.decode("utf-8"))
        self.assertTrue(ov["demo_mode"])
        self.assertEqual(ov["trend"]["days"], 14)
        self.assertEqual(len(ov["trend"]["series"]), 14)

        st_cal, _, raw_cal = self._get("/api/calendar")
        self.assertEqual(st_cal, 200)
        cal = json.loads(raw_cal.decode("utf-8"))
        self.assertGreaterEqual(len(cal["items"]), 3)

        st_csv, headers_csv, raw_csv = self._get("/api/export/report?format=csv")
        self.assertEqual(st_csv, 200)
        self.assertIn("attachment", headers_csv.get("Content-Disposition", ""))
        self.assertIn("Platform,Status,Format", raw_csv.decode("utf-8"))

        st_csv_f, _, raw_csv_f = self._get("/api/export/report?format=csv&start=2099-01-01&end=2099-01-31")
        self.assertEqual(st_csv_f, 200)
        self.assertEqual(len(raw_csv_f.decode("utf-8").strip().splitlines()), 1)

        st_ws, _, raw_ws = self._get("/api/workspaces")
        self.assertEqual(st_ws, 200)
        ws = json.loads(raw_ws.decode("utf-8"))
        self.assertGreaterEqual(len(ws["workspaces"]), 3)

        st_su, _, raw_su = self._get("/api/setup/status")
        self.assertEqual(st_su, 200)
        su = json.loads(raw_su.decode("utf-8"))
        self.assertEqual(len(su["readiness"]), 3)

        st_nh, _, raw_nh = self._get("/api/notify/history")
        self.assertEqual(st_nh, 200)
        nh = json.loads(raw_nh.decode("utf-8"))
        self.assertGreaterEqual(len(nh["history"]), 2)

        for hist_ep, diff_ep in (
            ("/api/studio/x/history", "/api/studio/x/diff"),
            ("/api/studio/xiaohongshu/history", "/api/studio/xiaohongshu/diff"),
        ):
            st_dh, _, raw_dh = self._get(hist_ep)
            self.assertEqual(st_dh, 200)
            dh = json.loads(raw_dh.decode("utf-8"))
            self.assertGreaterEqual(len(dh["history"]), 2)

            req_diff = urllib.request.Request(
                f"http://127.0.0.1:{self.port}{diff_ep}",
                data=json.dumps({"version_id": dh["history"][0]["version_id"]}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with self.opener.open(req_diff, timeout=5) as resp_diff:
                self.assertEqual(resp_diff.status, 200)
                diff_body = json.loads(resp_diff.read().decode("utf-8"))
                self.assertTrue(diff_body["ok"])
                self.assertGreaterEqual(len(diff_body["fields"]), 4)

        st_tpl, _, raw_tpl = self._get("/api/templates")
        self.assertEqual(st_tpl, 200)
        tpl = json.loads(raw_tpl.decode("utf-8"))
        self.assertEqual(len(tpl["x"]), 3)
        self.assertEqual(len(tpl["xiaohongshu"]), 8)
        self.assertEqual(len(tpl["douyin"]), 2)

        st_zip, hdr_zip, raw_zip = self._get("/api/workspaces/export")
        self.assertEqual(st_zip, 200)
        self.assertIn("application/zip", hdr_zip.get("Content-Type", ""))
        with zipfile.ZipFile(io.BytesIO(raw_zip), "r") as zf:
            self.assertIn("demo_overview.json", zf.namelist())

        # Verify read-only POST /api/studio/preview-html works in demo mode for X & XHS
        for plat, payload in (
            ("x", {"platform": "x", "draft": {"card_headline": "Demo Preview", "card_style": "clean_saas"}}),
            ("xiaohongshu", {"platform": "xiaohongshu", "draft": {"format_id": "vs_compare", "title": "对比测试", "slides": ["图1", "图2"]}}),
        ):
            req_p = urllib.request.Request(
                f"http://127.0.0.1:{self.port}/api/studio/preview-html",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with self.opener.open(req_p, timeout=5) as resp_p:
                self.assertEqual(resp_p.status, 200)
                body_p = json.loads(resp_p.read().decode("utf-8"))
                self.assertTrue(body_p["ok"])
                if plat == "x":
                    self.assertIn("Demo Preview", body_p["html"])
                    self.assertIn("#4F46E5", body_p["html"])
                else:
                    self.assertEqual(len(body_p["slides_html"]), 2)
                    self.assertIn("对比测试", body_p["slides_html"][0])

        req_probe = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/notify/test-channel",
            data=json.dumps({"channel": "feishu"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.opener.open(req_probe, timeout=5) as resp_probe:
            self.assertEqual(resp_probe.status, 200)
            probe_body = json.loads(resp_probe.read().decode("utf-8"))
            self.assertTrue(probe_body["ok"])
            self.assertEqual(probe_body["results"][0]["latency_ms"], 42)

        for bad_url in (
            "/api/accounts/config",
            "/api/calendar/schedule",
            "/api/calendar/update",
            "/api/router/autofix-task",
            "/api/router/apply-presets",
            "/api/router/schedule-task",
            "/api/workspaces/import",
            "/api/tasks/delete",
        ):
            method = "PUT" if "accounts" in bad_url else "POST"
            req = urllib.request.Request(
                f"http://127.0.0.1:{self.port}{bad_url}",
                data=b"{}",
                headers={"Content-Type": "application/json"},
                method=method,
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                self.opener.open(req, timeout=5)
            self.assertEqual(ctx.exception.code, 403)
            ctx.exception.close()

    def test_demo_profile_switching(self) -> None:
        def post_profile(prof: str) -> tuple[int, dict[str, object]]:
            req = urllib.request.Request(
                f"http://127.0.0.1:{self.port}/api/demo/profile",
                data=json.dumps({"profile": prof}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with self.opener.open(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))

        st_cb, body_cb = post_profile("crossborder")
        self.assertEqual(st_cb, 200)
        self.assertEqual(body_cb["demo_profile"], "crossborder")

        _, _, raw_ov_cb = self._get("/api/overview")
        ov_cb = json.loads(raw_ov_cb.decode("utf-8"))
        self.assertEqual(ov_cb["demo_profile"], "crossborder")
        self.assertEqual(ov_cb["total_items"], 42)

        _, _, raw_ws_cb = self._get("/api/workspaces")
        ws_cb = json.loads(raw_ws_cb.decode("utf-8"))
        self.assertEqual(ws_cb["active"], "dtc-us-flagship")

        _, _, raw_md_cb = self._get("/api/export/report?format=md")
        self.assertIn("AeroBrew", raw_md_cb.decode("utf-8"))

        st_mcn, body_mcn = post_profile("mcn")
        self.assertEqual(st_mcn, 200)
        self.assertEqual(body_mcn["demo_profile"], "mcn")

        _, _, raw_ov_mcn = self._get("/api/overview")
        ov_mcn = json.loads(raw_ov_mcn.decode("utf-8"))
        self.assertEqual(ov_mcn["demo_profile"], "mcn")
        self.assertEqual(ov_mcn["total_items"], 128)

        _, _, raw_ws_mcn = self._get("/api/workspaces")
        ws_mcn = json.loads(raw_ws_mcn.decode("utf-8"))
        self.assertEqual(ws_mcn["active"], "mcn-hq")

        req_bad = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/demo/profile",
            data=json.dumps({"profile": "unknown_xyz"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.opener.open(req_bad, timeout=5)
        self.assertEqual(ctx.exception.code, 400)
        ctx.exception.close()


class TestWorkspacesAndTemplates(unittest.TestCase):
    def test_workspace_isolation_and_restore(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base_rt = Path(td) / "runtime"
            def_cfg = Path(td) / "accounts.local.yaml"
            reg_path = base_rt / "workspaces.json"

            orig_base = workspaces.BASE_RUNTIME_DIR
            orig_def_cfg = workspaces.DEFAULT_CONFIG_PATH
            orig_reg = workspaces.REGISTRY_PATH
            workspaces.BASE_RUNTIME_DIR = base_rt
            workspaces.DEFAULT_CONFIG_PATH = def_cfg
            workspaces.REGISTRY_PATH = reg_path
            try:
                created = workspaces.create_workspace("brand-alpha", "Alpha Brand")
                self.assertEqual(created["slug"], "brand-alpha")
                reg = workspaces.switch_workspace("brand-alpha")
                self.assertEqual(reg["active"], "brand-alpha")
                self.assertEqual(server.RUNTIME_ROOT, (base_rt / "workspaces" / "brand-alpha").resolve())
                self.assertTrue((base_rt / "workspaces" / "brand-alpha" / "state.db").exists())

                # Write dummy draft & brand preset and verify ZIP backup includes presets and excludes accounts.local.yaml
                x_dir = base_rt / "workspaces" / "brand-alpha" / "x"
                (x_dir / "current_draft.json").write_text('{"main_post":"test"}', encoding="utf-8")
                workspaces.save_preset("Alpha Backup Preset", "x", {"card_style": "clean_saas"})
                zname, zbytes = workspaces.export_workspace_zip("brand-alpha")
                self.assertEqual(zname, "brand-alpha-workspace-backup.zip")
                with zipfile.ZipFile(io.BytesIO(zbytes), "r") as zf:
                    names = zf.namelist()
                    self.assertIn("x/current_draft.json", names)
                    self.assertIn("workspace_templates.json", names)
                    self.assertIn("workspace_manifest.json", names)
                    self.assertNotIn("accounts.local.yaml", names)
                # Verify ZIP backup restore into a fresh isolated workspace + security checks
                restored = workspaces.import_workspace_zip(zbytes, target_slug="brand-restored", target_name="Restored Brand")
                self.assertTrue(restored["ok"])
                self.assertEqual(restored["slug"], "brand-restored")
                self.assertEqual(restored["active"], "brand-restored")
                self.assertIn("x/current_draft.json", restored["restored_files"])
                self.assertIn("workspace_templates.json", restored["restored_files"])
                self.assertTrue((base_rt / "workspaces" / "brand-restored" / "x" / "current_draft.json").is_file())

                # Reject path traversal in malicious ZIP
                evil_buf = io.BytesIO()
                with zipfile.ZipFile(evil_buf, "w") as ezf:
                    ezf.writestr("../escape.txt", "nope")
                with self.assertRaises(ValueError):
                    workspaces.import_workspace_zip(evil_buf.getvalue(), target_slug="evil-ws")

                workspaces.delete_workspace("brand-restored")
                workspaces.switch_workspace("brand-alpha")
                workspaces.delete_preset("Alpha Backup Preset", "x")

                with self.assertRaises(ValueError):
                    workspaces.delete_workspace("default")

                # Verify workspace template presets save/list/delete
                saved_presets = workspaces.save_preset("Alpha Editorial", "x", {"card_style": "editorial_paper"})
                self.assertEqual(len(saved_presets), 1)
                self.assertEqual(workspaces.list_presets()[0]["name"], "Alpha Editorial")
                after_del_pre = workspaces.delete_preset("Alpha Editorial", "x")
                self.assertEqual(after_del_pre, [])

                after_del = workspaces.delete_workspace("brand-alpha")
                self.assertEqual(after_del["active"], "default")
                self.assertFalse((base_rt / "workspaces" / "brand-alpha").exists())
            finally:
                workspaces.BASE_RUNTIME_DIR = orig_base
                workspaces.DEFAULT_CONFIG_PATH = orig_def_cfg
                workspaces.REGISTRY_PATH = orig_reg
                workspaces.apply_active_workspace()

    def test_template_catalog_and_dark_xhs_html(self) -> None:
        cat = renderer.get_template_catalog()
        self.assertEqual(len(cat["x"]), 3)
        self.assertEqual(len(cat["xiaohongshu"]), 8)
        self.assertEqual(len(cat["douyin"]), 2)
        html_doc = renderer._build_xhs_slide_html(
            renderer.XHS_THEMES["memo_dark"],
            is_cover=False,
            title="深夜复盘笔记",
            text="少堆套话，多写实操细节。",
            index=2,
            total=3,
            footer_tag="Demo",
        )
        self.assertIn("rgba(255,255,255,0.12)", html_doc)

        for style_id in ("terminal_dark", "editorial_paper", "clean_saas"):
            sid, x_html = renderer.build_x_card_html(
                {"card_style": style_id, "card_headline": f"Skin {style_id}"},
                handle_override="@demo",
            )
            self.assertEqual(sid, style_id)
            self.assertIn(f"Skin {style_id}", x_html)

        fmt, slides_html = renderer.build_xhs_slides_html(
            {"format_id": "vs_compare", "title": "实测对比", "slides": ["第一页", "第二页"]},
            footer_tag_override="咖啡品牌官号",
        )
        self.assertEqual(fmt, "vs_compare")
        self.assertEqual(len(slides_html), 2)
        self.assertIn("咖啡品牌官号", slides_html[0])


class TestMCPServer(unittest.TestCase):
    def test_initialize_list_and_call_tools(self) -> None:
        init_res = mcp_server.handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        self.assertEqual(init_res["result"]["serverInfo"]["name"], "social-ops-agent")

        list_res = mcp_server.handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        tools = list_res["result"]["tools"]
        self.assertGreaterEqual(len(tools), 10)
        tool_names = {t["name"] for t in tools}
        self.assertIn("social_ops_complete_task", tool_names)
        self.assertIn("social_ops_list_tasks", tool_names)
        self.assertIn("social_ops_autofix_content", tool_names)

        tpl_res = mcp_server.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "social_ops_list_templates", "arguments": {}},
            }
        )
        self.assertFalse(tpl_res["result"]["isError"])
        tpl_payload = json.loads(tpl_res["result"]["content"][0]["text"])
        self.assertEqual(len(tpl_payload["xiaohongshu"]), 8)

        comp_res = mcp_server.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {
                    "name": "social_ops_check_compliance",
                    "arguments": {"platform": "x", "body": "Macro liquidity #Crypto"},
                },
            }
        )
        comp_payload = json.loads(comp_res["result"]["content"][0]["text"])
        self.assertFalse(comp_payload["passed"])

    def test_mcp_zero_copy_complete_task_and_autofix(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            rt = Path(td) / "runtime"
            orig_rt = router.RUNTIME_DIR
            orig_tasks = router.TASKS_DIR
            orig_sdb_rt = state_db.RUNTIME_DIR
            orig_db = state_db.DEFAULT_DB_PATH
            router.RUNTIME_DIR = rt
            router.TASKS_DIR = rt / "tasks"
            state_db.RUNTIME_DIR = rt
            state_db.DEFAULT_DB_PATH = rt / "state.db"
            try:
                brief_res = mcp_server.handle_request(
                    {
                        "jsonrpc": "2.0",
                        "id": 20,
                        "method": "tools/call",
                        "params": {
                            "name": "social_ops_route_topic",
                            "arguments": {"topic": "MCP零粘贴自动化闭环", "platforms": ["x", "xiaohongshu"]},
                        },
                    }
                )
                self.assertFalse(brief_res["result"]["isError"])
                task_id = json.loads(brief_res["result"]["content"][0]["text"])["task_id"]

                pending_res = mcp_server.handle_request(
                    {
                        "jsonrpc": "2.0",
                        "id": 21,
                        "method": "tools/call",
                        "params": {"name": "social_ops_list_tasks", "arguments": {"pending_only": True}},
                    }
                )
                pending_ids = [t["task_id"] for t in json.loads(pending_res["result"]["content"][0]["text"])["tasks"]]
                self.assertIn(task_id, pending_ids)

                complete_res = mcp_server.handle_request(
                    {
                        "jsonrpc": "2.0",
                        "id": 22,
                        "method": "tools/call",
                        "params": {
                            "name": "social_ops_complete_task",
                            "arguments": {
                                "task_id": task_id,
                                "auto_fix": True,
                                "dispatch_to_studios": True,
                                "bundle": {
                                    "x": {
                                        "main_post": "Zero-copy MCP handoffs eliminate manual copy-paste #MCP",
                                        "card_headline": "Zero-Copy MCP Handoff",
                                        "card_metrics": [],
                                        "reply_angle": "How do you wire local tools into your editor?",
                                    },
                                    "xiaohongshu": {
                                        "format_id": "life_comic",
                                        "title": "我用MCP做自动排期！！",
                                        "body": "以前复制粘贴很麻烦，现在一键直达工作台，省心多了。",
                                        "hashtags": ["#效率日常"],
                                        "slide_outline": ["封面", "步骤"],
                                    },
                                },
                            },
                        },
                    }
                )
                self.assertFalse(complete_res["result"]["isError"], complete_res)
                comp_out = json.loads(complete_res["result"]["content"][0]["text"])
                self.assertTrue(comp_out["compliance"]["all_passed"], comp_out)
                self.assertTrue(comp_out["dispatched"]["x"])
                self.assertTrue(comp_out["dispatched"]["xiaohongshu"])
                self.assertTrue((rt / "x" / "current_draft.json").is_file())
                self.assertTrue((rt / "xiaohongshu" / "current_draft.json").is_file())
            finally:
                router.RUNTIME_DIR = orig_rt
                router.TASKS_DIR = orig_tasks
                state_db.RUNTIME_DIR = orig_sdb_rt
                state_db.DEFAULT_DB_PATH = orig_db

    def test_resources_and_stdio_framing(self) -> None:
        res_list = mcp_server.handle_request({"jsonrpc": "2.0", "id": 10, "method": "resources/list"})
        uris = [r["uri"] for r in res_list["result"]["resources"]]
        self.assertIn("social-ops://policy/x", uris)
        self.assertGreaterEqual(len(uris), 7)

        res_read = mcp_server.handle_request(
            {"jsonrpc": "2.0", "id": 11, "method": "resources/read", "params": {"uri": "social-ops://policy/x"}}
        )
        self.assertIn("readonly_draft", res_read["result"]["contents"][0]["text"])

        def frame(obj: dict[str, object]) -> bytes:
            raw = json.dumps(obj).encode("utf-8")
            return f"Content-Length: {len(raw)}\r\n\r\n".encode("ascii") + raw

        stdin_bytes = frame({"jsonrpc": "2.0", "id": 1, "method": "initialize"}) + frame(
            {"jsonrpc": "2.0", "id": 2, "method": "resources/list"}
        )
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "core" / "agent_cli.py"), "mcp"],
            input=stdin_bytes,
            capture_output=True,
            timeout=10,
            check=True,
        )
        out = proc.stdout
        self.assertIn(b"Content-Length:", out)
        self.assertIn(b"social-ops://policy/x", out)


class TestGuardrailsAutoFix(unittest.TestCase):
    def test_autofix_x_xhs_douyin(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db_path = Path(td) / "af.db"
            fx_x = guardrails.auto_fix_content(
                platform="x",
                body="Real yields remain sticky #Macro https://example.com",
                db_path=db_path,
            )
            self.assertTrue(fx_x["compliance"]["passed"], fx_x)
            self.assertNotIn("#Macro", fx_x["body"])

            fx_xhs = guardrails.auto_fix_content(
                platform="xiaohongshu",
                title="我把出片写成Skill！！",
                body="本质上来说真的太好用了！！",
                db_path=db_path,
            )
            self.assertTrue(fx_xhs["compliance"]["passed"], fx_xhs)
            self.assertNotIn("Skill", fx_xhs["title"])

            fx_dy = guardrails.auto_fix_content(
                platform="douyin",
                title="普通人实测AI 去小红书",
                body="一起看看真实效果",
                db_path=db_path,
            )
            self.assertTrue(fx_dy["compliance"]["passed"], fx_dy)
            self.assertIn("#抖音前沿科技首发计划", fx_dy["title"])


class TestDraftRecoveryFrontend(unittest.TestCase):
    def test_recovery_script_and_banners_wired(self) -> None:
        html = (REPO_ROOT / "web" / "static" / "index.html").read_text(encoding="utf-8")
        self.assertIn('/static/draft_recovery.js', html)
        for banner_id in ("x-recovery-banner", "xhs-recovery-banner", "dy-recovery-banner"):
            self.assertIn(f'id="{banner_id}"', html)

    def test_draft_recovery_js_unit_suite(self) -> None:
        node_bin = shutil.which("node")
        if not node_bin:
            self.skipTest("node not installed")
        proc = subprocess.run(
            [node_bin, str(REPO_ROOT / "tests" / "test_draft_recovery.js")],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("PASS:", proc.stdout)


class TestServerPublisherPipeline(unittest.TestCase):
    def test_oauth1_header_and_config_mask_clear(self) -> None:
        hdr = publisher.build_oauth1_header(
            method="POST",
            url="https://api.x.com/2/tweets",
            consumer_key="ck_test",
            consumer_secret="cs_test",
            token="tk_test",
            token_secret="ts_test",
            nonce="fixednonce123",
            timestamp="1700000000",
        )
        self.assertTrue(hdr.startswith("OAuth "))
        self.assertIn('oauth_consumer_key="ck_test"', hdr)
        self.assertIn('oauth_signature_method="HMAC-SHA1"', hdr)
        self.assertIn("oauth_signature=", hdr)

        with tempfile.TemporaryDirectory() as td:
            orig_cfg = notifier.LOCAL_CONFIG_PATH
            orig_db = state_db.DEFAULT_DB_PATH
            try:
                notifier.LOCAL_CONFIG_PATH = Path(td) / "accounts.local.yaml"
                state_db.DEFAULT_DB_PATH = Path(td) / "state.db"
                st1 = publisher.save_publishing_config(
                    api_key="key_demo_123456",
                    api_secret="sec_demo_123456",
                    access_token="tok_demo_123456",
                    access_token_secret="tsec_demo_123456",
                )
                self.assertTrue(st1["x_api_v2"]["configured"])
                self.assertNotIn("key_demo_123456", st1["x_api_v2"]["api_key_masked"])

                st2 = publisher.save_publishing_config(clear_x_api=True)
                self.assertFalse(st2["x_api_v2"]["configured"])
            finally:
                notifier.LOCAL_CONFIG_PATH = orig_cfg
                state_db.DEFAULT_DB_PATH = orig_db

    def test_enqueue_compliance_handoff_edge_claim_and_confirm(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            rt = Path(td) / "runtime"
            db_path = rt / "state.db"
            (rt / "x").mkdir(parents=True, exist_ok=True)
            (rt / "xiaohongshu").mkdir(parents=True, exist_ok=True)

            orig_rt = state_db.RUNTIME_DIR
            orig_db = state_db.DEFAULT_DB_PATH
            orig_cfg = notifier.LOCAL_CONFIG_PATH
            try:
                state_db.RUNTIME_DIR = rt
                state_db.DEFAULT_DB_PATH = db_path
                notifier.LOCAL_CONFIG_PATH = Path(td) / "accounts.local.yaml"

                # 1. X non-compliant draft blocked on execute
                (rt / "x" / "current_draft.json").write_text(
                    json.dumps({"main_post": "Rates moved #Macro https://example.com", "card_headline": "Macro"}),
                    encoding="utf-8",
                )
                bad = publisher.enqueue_from_studio(platform="x", mode="x_api_v2", execute_now=True, db_path=db_path)
                self.assertFalse(bad["ok"])
                self.assertEqual(bad["job"]["status"], "failed")

                # 2. X compliant draft passes dry_run
                (rt / "x" / "current_draft.json").write_text(
                    json.dumps({"main_post": "Real yields stayed sticky while order book depth thinned into close.", "card_headline": "Macro Tape"}),
                    encoding="utf-8",
                )
                (rt / "x" / "card.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
                good = publisher.enqueue_from_studio(
                    platform="x", mode="x_api_v2", execute_now=True, dry_run=True, db_path=db_path
                )
                self.assertTrue(good["ok"], good)
                self.assertEqual(good["preview"]["media_files"], ["card.png"])

                # 3. Xiaohongshu browser_handoff stages media + manifest and confirms into state_db
                (rt / "xiaohongshu" / "current_draft.json").write_text(
                    json.dumps({
                        "title": "下班后随手记录的一天",
                        "body": "今天整理桌面顺手把日常流程理顺了，效率比之前轻松不少。",
                        "format_id": "life_comic",
                        "hashtags": ["#生活记录"],
                    }, ensure_ascii=False),
                    encoding="utf-8",
                )
                (rt / "xiaohongshu" / "card_01.png").write_bytes(b"\x89PNG\r\n\x1a\nxhs")
                staged = publisher.enqueue_from_studio(
                    platform="xiaohongshu", mode="browser_handoff", execute_now=True, db_path=db_path
                )
                self.assertTrue(staged["ok"], staged)
                self.assertEqual(staged["job"]["status"], "awaiting_confirm")
                self.assertIn("card_01.png", staged["staged_files"])

                # Path traversal blocked on artifact lookup
                self.assertIsNone(publisher.resolve_job_artifact(staged["job"]["id"], "../state.db", db_path=db_path))
                art = publisher.resolve_job_artifact(staged["job"]["id"], "card_01.png", db_path=db_path)
                self.assertIsNotNone(art)

                confirmed = publisher.confirm_job_published(
                    staged["job"]["id"], external_url="https://www.xiaohongshu.com/explore/demo1", db_path=db_path
                )
                self.assertEqual(confirmed["job"]["status"], "published")
                items = state_db.list_calendar_items(platform="xiaohongshu", db_path=db_path)
                self.assertTrue(any(it.get("title") == "下班后随手记录的一天" for it in items))

                # 4. Edge Worker atomic claim
                ew = publisher.enqueue_from_studio(platform="xiaohongshu", mode="edge_worker", db_path=db_path)
                claimed = state_db.claim_next_edge_job("mac-mini-home", platforms=["xiaohongshu"], db_path=db_path)
                self.assertIsNotNone(claimed)
                self.assertEqual(claimed["id"], ew["job"]["id"])
                self.assertEqual(claimed["status"], "preparing")
                self.assertIsNone(state_db.claim_next_edge_job("mac-mini-home", platforms=["xiaohongshu"], db_path=db_path))
            finally:
                state_db.RUNTIME_DIR = orig_rt
                state_db.DEFAULT_DB_PATH = orig_db
                notifier.LOCAL_CONFIG_PATH = orig_cfg


class TestAuthRBACApprovalAndBranding(unittest.TestCase):
    def test_password_hash_session_token_and_rbac(self) -> None:
        h = auth.hash_password("s3cr3t-pass!")
        self.assertTrue(auth.verify_password("s3cr3t-pass!", h))
        self.assertFalse(auth.verify_password("wrong", h))

        with tempfile.TemporaryDirectory() as td:
            orig_sec = auth.SESSION_SECRET_PATH
            try:
                auth.SESSION_SECRET_PATH = Path(td) / ".session_secret"
                tok = auth.create_session_token("ops_user", "operator")
                parsed = auth.verify_session_token(tok)
                self.assertIsNotNone(parsed)
                self.assertEqual(parsed["username"], "ops_user")
                self.assertEqual(parsed["role"], "operator")
                # Tampered signature rejected
                self.assertIsNone(auth.verify_session_token(tok + "x"))
            finally:
                auth.SESSION_SECRET_PATH = orig_sec

        # RBAC matrix
        self.assertTrue(auth.check_permission("admin", "POST", "/api/approvals/decide"))
        self.assertTrue(auth.check_permission("admin", "POST", "/api/branding"))
        self.assertTrue(auth.check_permission("operator", "PUT", "/api/studio/x/draft"))
        self.assertTrue(auth.check_permission("operator", "POST", "/api/approvals/submit"))
        self.assertFalse(auth.check_permission("operator", "POST", "/api/approvals/decide"))
        self.assertFalse(auth.check_permission("operator", "POST", "/api/publish/config"))
        self.assertFalse(auth.check_permission("operator", "POST", "/api/workspaces/delete"))
        self.assertTrue(auth.check_permission("viewer", "GET", "/api/overview"))
        self.assertFalse(auth.check_permission("viewer", "PUT", "/api/studio/x/draft"))
        self.assertFalse(auth.check_permission("viewer", "POST", "/api/approvals/submit"))

    def test_approvals_and_whitelabel_branding(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db_path = Path(td) / "state.db"
            brand_path = Path(td) / "branding.local.yaml"
            orig_brand = branding.BRANDING_CONFIG_PATH
            try:
                branding.BRANDING_CONFIG_PATH = brand_path
                saved = branding.save_branding(
                    {
                        "brand_name": "Starlight Agency OS",
                        "brand_tagline": "MCN Matrix Workbench",
                        "accent_color": "#0ea5e9",
                        "report_footer": "Confidential · Starlight Agency",
                    },
                    path=brand_path,
                )
                self.assertEqual(saved["brand_name"], "Starlight Agency OS")
                self.assertEqual(saved["accent_color"], "#0ea5e9")

                _, _, md = state_db.export_report(fmt="md", db_path=db_path)
                self.assertIn("# Starlight Agency OS", md)
                self.assertIn("Confidential · Starlight Agency", md)

                with self.assertRaises(ValueError):
                    branding.save_branding({"accent_color": "not-a-hex"}, path=brand_path)

                r1 = state_db.set_approval_status(
                    platform="xiaohongshu",
                    target_key="current",
                    status="in_review",
                    title="测试标题",
                    submitted_by="ops_lily",
                    comment="请主管审核",
                    db_path=db_path,
                )
                self.assertEqual(r1["status"], "in_review")

                r2 = state_db.set_approval_status(
                    platform="xiaohongshu",
                    target_key="current",
                    status="approved",
                    reviewed_by="admin",
                    comment="通过",
                    db_path=db_path,
                )
                self.assertEqual(r2["status"], "approved")
                self.assertEqual(r2["submitted_by"], "ops_lily")
                self.assertEqual(r2["reviewed_by"], "admin")
            finally:
                branding.BRANDING_CONFIG_PATH = orig_brand


class TestWorkspaceHealthAndBrandKit(unittest.TestCase):
    def test_brand_kit_injection_and_readonly_portfolio_health(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base_rt = Path(td) / "runtime"
            orig_base = workspaces.BASE_RUNTIME_DIR
            orig_reg = workspaces.REGISTRY_PATH
            orig_rt = state_db.RUNTIME_DIR
            orig_db = state_db.DEFAULT_DB_PATH
            orig_tasks = router.TASKS_DIR
            try:
                workspaces.BASE_RUNTIME_DIR = base_rt
                workspaces.REGISTRY_PATH = base_rt / "workspaces.json"
                base_rt.mkdir(parents=True, exist_ok=True)
                state_db.RUNTIME_DIR = base_rt
                state_db.DEFAULT_DB_PATH = base_rt / "state.db"
                router.TASKS_DIR = base_rt / "tasks"

                # Save Brand Kit in default workspace and verify prompt injection
                kit = workspaces.save_brand_kit(
                    {
                        "brand_name": "AeroBrew Labs",
                        "industry": "Portable Espresso Hardware",
                        "target_audience": "Remote engineers & travelers",
                        "brand_voice": "Crisp, data-backed, zero fluff",
                        "product_facts": "20-bar pressure, 450g titanium body, USB-C 30 shots/charge",
                        "forbidden_claims": "World's #1, miracle",
                    },
                    runtime_dir=base_rt,
                )
                self.assertTrue(kit["configured"])
                task = router.build_multiplatform_brief(topic="Portable coffee on long flights", platforms=["x"])
                self.assertIn("AeroBrew Labs", task["prompt_md"])
                self.assertIn("20-bar pressure", task["prompt_md"])
                self.assertIn("World's #1", task["prompt_md"])

                # Populate draft, overdue schedule, pending approval, and pending publish job
                (base_rt / "x").mkdir(parents=True, exist_ok=True)
                (base_rt / "x" / "current_draft.json").write_text('{"main_post":"test"}', encoding="utf-8")
                state_db.schedule_content_item(
                    platform="x", title="Overdue Post", scheduled_date="2026-12-01", db_path=base_rt / "state.db"
                )
                state_db.schedule_content_item(
                    platform="x", title="Upcoming Post", scheduled_date="2026-12-20", db_path=base_rt / "state.db"
                )
                state_db.set_approval_status(
                    platform="x", status="in_review", title="Review Me", db_path=base_rt / "state.db"
                )
                state_db.create_publish_job(
                    job_id="pub_x_health_1",
                    platform="x",
                    mode="x_api_v2",
                    title="Queued X",
                    payload={"body": "test"},
                    db_path=base_rt / "state.db",
                )

                # Create a second workspace without switching active away from default
                workspaces.create_workspace("brand-beta", "Brand Beta")
                health = workspaces.get_portfolio_health(today="2026-12-12")
                self.assertEqual(health["active"], "default")
                by_slug = {w["slug"]: w for w in health["workspaces"]}
                d_row = by_slug["default"]
                self.assertEqual(d_row["draft_count"], 1)
                self.assertEqual(d_row["overdue_count"], 1)
                self.assertEqual(d_row["upcoming_count"], 1)
                self.assertEqual(d_row["pending_approvals"], 1)
                self.assertEqual(d_row["pending_publish_jobs"], 1)
                self.assertTrue(d_row["brand_kit_ready"])
                warn_codes = {w["code"] for w in d_row["warnings"]}
                self.assertIn("overdue_schedule", warn_codes)
                self.assertIn("pending_approval", warn_codes)
                self.assertIn("pending_publish", warn_codes)

                b_row = by_slug["brand-beta"]
                self.assertFalse(b_row["brand_kit_ready"])
                self.assertEqual(b_row["warnings"][0]["code"], "no_brand_kit")
            finally:
                workspaces.BASE_RUNTIME_DIR = orig_base
                workspaces.REGISTRY_PATH = orig_reg
                state_db.RUNTIME_DIR = orig_rt
                state_db.DEFAULT_DB_PATH = orig_db
                router.TASKS_DIR = orig_tasks


class TestCalendarBatchShift(unittest.TestCase):
    def test_batch_shift_dry_run_apply_and_skip_published(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db_path = Path(td) / "cal.db"
            s1 = state_db.schedule_content_item(
                platform="xiaohongshu", title="Shift Me 1", scheduled_date="2026-12-10", db_path=db_path
            )
            s2 = state_db.schedule_content_item(
                platform="x", title="Shift Me 2", scheduled_date="2026-12-11", db_path=db_path
            )
            state_db.mark_published(
                platform="douyin", external_id="dy_pub_1", title="Already Published", db_path=db_path
            )
            items = state_db.list_calendar_items(db_path=db_path)
            pub_item = next(it for it in items if it["status"] == "published")

            ids = [s1["id"], s2["id"], pub_item["id"]]
            preview = state_db.batch_shift_calendar_dates(ids, 3, dry_run=True, db_path=db_path)
            self.assertTrue(preview["dry_run"])
            self.assertEqual(preview["shifted_count"], 2)
            self.assertEqual(len(preview["skipped"]), 1)
            self.assertEqual(preview["changes"][0]["before_date"], "2026-12-10")
            self.assertEqual(preview["changes"][0]["after_date"], "2026-12-13")

            # Verify dry_run did not mutate DB
            before_items = {it["id"]: it["date_key"] for it in state_db.list_calendar_items(db_path=db_path)}
            self.assertEqual(before_items[s1["id"]], "2026-12-10")

            # Apply live shift
            applied = state_db.batch_shift_calendar_dates(ids, 3, dry_run=False, db_path=db_path)
            self.assertFalse(applied["dry_run"])
            self.assertEqual(applied["shifted_count"], 2)
            after_items = {it["id"]: it["date_key"] for it in state_db.list_calendar_items(db_path=db_path)}
            self.assertEqual(after_items[s1["id"]], "2026-12-13")
            self.assertEqual(after_items[s2["id"]], "2026-12-14")


class TestEdgeWorkerScript(unittest.TestCase):
    def test_edge_worker_claim_download_sanitize_and_report(self) -> None:
        import importlib.util

        spec = importlib.util.spec_from_file_location("edge_worker", str(REPO_ROOT / "scripts" / "edge_worker.py"))
        mod = importlib.util.module_from_spec(spec)
        assert spec and spec.loader
        spec.loader.exec_module(mod)

        reported: list[dict[str, object]] = []
        manifest = {
            "job_id": "pub_xhs_edge_1",
            "platform": "xiaohongshu",
            "creator_url": "https://creator.xiaohongshu.com/publish/publish",
            "payload": {
                "title": "家宽节点发布测试",
                "body": "正文内容测试",
                "hashtags": ["#AI日常"],
            },
            "files": ["card_01.png", "../escape.txt"],
        }

        def fake_opener(req, timeout):
            url = req.full_url
            if url.endswith("/api/publish/edge/claim"):
                self.assertEqual(req.get_header("Authorization"), "Bearer tok-xyz")
                return json.dumps(
                    {
                        "ok": True,
                        "job": {"id": "pub_xhs_edge_1", "platform": "xiaohongshu", "title": "家宽节点发布测试"},
                    }
                ).encode("utf-8")
            if url.endswith("/artifact/handoff_manifest.json"):
                return json.dumps(manifest, ensure_ascii=False).encode("utf-8")
            if url.endswith("/artifact/card_01.png"):
                return b"\x89PNG\r\n\x1a\nedge"
            if url.endswith("/api/publish/edge/report"):
                body = json.loads(req.data.decode("utf-8"))
                reported.append(body)
                return json.dumps({"ok": True, "job": {"id": body["job_id"], "status": body["status"]}}).encode("utf-8")
            raise AssertionError(f"Unexpected request URL: {url}")

        with tempfile.TemporaryDirectory() as td:
            client = mod.EdgeWorkerClient("https://ops.example.com", token="tok-xyz", opener=fake_opener)
            res = mod.process_one_cycle(
                client,
                worker_id="home-mac",
                work_dir=Path(td),
                platforms=["xiaohongshu"],
                open_browser=False,
                interactive=False,
            )
            self.assertIsNotNone(res)
            self.assertEqual(res["status"], "awaiting_confirm")
            self.assertEqual(res["files"], ["card_01.png"])
            job_dir = Path(td) / "pub_xhs_edge_1"
            self.assertTrue((job_dir / "card_01.png").is_file())
            self.assertFalse((Path(td) / "escape.txt").exists())
            copy_txt = (job_dir / "copy_text.txt").read_text(encoding="utf-8")
            self.assertIn("家宽节点发布测试", copy_txt)
            self.assertIn("#AI日常", copy_txt)
            self.assertEqual(len(reported), 1)
            self.assertEqual(reported[0]["status"], "awaiting_confirm")


class TestSchedulerRunner(unittest.TestCase):
    def test_due_jobs_future_skip_and_overdue_digest(self) -> None:
        from datetime import datetime

        with tempfile.TemporaryDirectory() as td:
            rt = Path(td) / "runtime"
            db_path = rt / "state.db"
            (rt / "xiaohongshu").mkdir(parents=True, exist_ok=True)
            (rt / "xiaohongshu" / "card_01.png").write_bytes(b"\x89PNG\r\n\x1a\nsched")

            orig_rt = state_db.RUNTIME_DIR
            orig_db = state_db.DEFAULT_DB_PATH
            orig_cfg = notifier.LOCAL_CONFIG_PATH
            try:
                state_db.RUNTIME_DIR = rt
                state_db.DEFAULT_DB_PATH = db_path
                notifier.LOCAL_CONFIG_PATH = Path(td) / "accounts.local.yaml"

                # 1. Due browser_handoff job (scheduled_for <= now)
                state_db.create_publish_job(
                    job_id="pub_xhs_due",
                    platform="xiaohongshu",
                    mode="browser_handoff",
                    title="到期小红书笔记",
                    payload={"title": "下班后整理流程的一天", "body": "今天顺手把工作流理顺了，省下很多重复操作。", "format_id": "life_comic"},
                    media_paths=["xiaohongshu/card_01.png"],
                    scheduled_for="2026-12-12T09:00",
                    db_path=db_path,
                )
                # 2. Future job (must NOT be dispatched)
                state_db.create_publish_job(
                    job_id="pub_x_future",
                    platform="x",
                    mode="x_api_v2",
                    title="Future X",
                    payload={"title": "Future X", "body": "Liquidity stayed tight into the close."},
                    scheduled_for="2026-12-20T09:00",
                    db_path=db_path,
                )
                # 3. Overdue calendar item
                state_db.schedule_content_item(
                    platform="douyin", title="逾期抖音脚本", scheduled_date="2026-12-05", db_path=db_path
                )

                now_dt = datetime(2026, 12, 12, 10, 0)
                dry = scheduler.run_scheduler_tick(now=now_dt, dry_run=True, db_path=db_path)
                self.assertEqual(dry["due_jobs_found"], 1)
                self.assertEqual(dry["overdue_calendar_count"], 1)
                self.assertTrue(dry["overdue_notified"])
                # Dry-run should not mutate job status
                self.assertEqual(state_db.get_publish_job("pub_xhs_due", db_path=db_path)["status"], "queued")

                live = scheduler.run_scheduler_tick(now=now_dt, dry_run=False, db_path=db_path)
                self.assertEqual(live["due_jobs_found"], 1)
                self.assertEqual(state_db.get_publish_job("pub_xhs_due", db_path=db_path)["status"], "awaiting_confirm")
                self.assertEqual(state_db.get_publish_job("pub_x_future", db_path=db_path)["status"], "queued")
            finally:
                state_db.RUNTIME_DIR = orig_rt
                state_db.DEFAULT_DB_PATH = orig_db
                notifier.LOCAL_CONFIG_PATH = orig_cfg


class TestAssetsAndOverseasPlugins(unittest.TestCase):
    def test_asset_upload_validation_filter_delete_and_plugins_toggle(self) -> None:
        import base64

        with tempfile.TemporaryDirectory() as td:
            rt = Path(td) / "runtime"
            orig_rt = state_db.RUNTIME_DIR
            try:
                state_db.RUNTIME_DIR = rt
                png_b64 = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\nfake-png-bytes").decode("ascii")
                rec = assets.save_asset_base64(
                    filename="hero_product.png",
                    data_base64=png_b64,
                    tags="product, cover",
                    note="Hero shot",
                )
                self.assertEqual(rec["kind"], "image")
                self.assertEqual(rec["tags"], ["product", "cover"])
                self.assertTrue(rec["url"].startswith("/media/assets/"))

                # Filter by tag and kind
                self.assertEqual(len(assets.list_assets(kind="image", tag="product")), 1)
                self.assertEqual(len(assets.list_assets(kind="video")), 0)

                # Reject disallowed extension & mismatched magic bytes
                with self.assertRaises(ValueError):
                    assets.save_asset_base64(filename="evil.svg", data_base64=png_b64)
                with self.assertRaises(ValueError):
                    assets.save_asset_base64(
                        filename="fake.png",
                        data_base64=base64.b64encode(b"not-a-png").decode("ascii"),
                    )

                self.assertTrue(assets.delete_asset(rec["id"]))
                self.assertEqual(len(assets.list_assets()), 0)

                # Overseas platform plugins toggle
                p0 = plugins.list_plugins(rt)
                self.assertEqual(len(p0["plugins"]), 3)
                self.assertEqual(p0["enabled"], [])
                p1 = plugins.toggle_plugin("tiktok", True, rt)
                self.assertEqual(p1["enabled"], ["tiktok"])
                p2 = plugins.toggle_plugin("instagram", True, rt)
                self.assertEqual(p2["enabled"], ["instagram", "tiktok"])
                p3 = plugins.toggle_plugin("tiktok", False, rt)
                self.assertEqual(p3["enabled"], ["instagram"])
                with self.assertRaises(ValueError):
                    plugins.toggle_plugin("unknown_plat", True, rt)
            finally:
                state_db.RUNTIME_DIR = orig_rt


class TestLicensingAndAuditLogs(unittest.TestCase):
    def test_license_issue_verify_expiry_and_audit_csv(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            lic_path = Path(td) / "license.local.key"
            db_path = Path(td) / "audit.db"

            # Default community mode
            st0 = licensing.load_license_status(lic_path)
            self.assertEqual(st0["edition"], "community")
            self.assertFalse(st0["commercial"])

            # Issue & verify valid agency key
            key = licensing.issue_license_key(
                licensee="Starlight MCN",
                tier="agency",
                expires_at="2027-12-31",
                max_workspaces=25,
                secret="unit-test-secret",
            )
            ver = licensing.verify_license_key(key, secret="unit-test-secret", today="2026-12-12")
            self.assertTrue(ver["valid"])
            self.assertEqual(ver["licensee"], "Starlight MCN")
            self.assertEqual(ver["max_workspaces"], 25)

            # Tampered key rejected
            bad_sig = licensing.verify_license_key(key + "x", secret="unit-test-secret")
            self.assertFalse(bad_sig["valid"])
            self.assertEqual(bad_sig["reason"], "invalid_signature")

            # Expired key rejected
            exp = licensing.verify_license_key(key, secret="unit-test-secret", today="2028-01-01")
            self.assertFalse(exp["valid"])
            self.assertEqual(exp["reason"], "expired")

            # Persist and reload
            saved = licensing.save_license_key(key, path=lic_path, secret="unit-test-secret")
            self.assertTrue(saved["commercial"])
            self.assertEqual(saved["edition"], "agency")

            # Audit log write, list, and CSV export
            state_db.log_audit_event(
                actor="admin",
                role="admin",
                action="license.activate",
                target="agency",
                detail="Starlight MCN",
                db_path=db_path,
            )
            logs = state_db.list_audit_logs(limit=10, db_path=db_path)
            self.assertEqual(len(logs), 1)
            self.assertEqual(logs[0]["action"], "license.activate")
            fname, ctype, csv_text = state_db.export_audit_logs_csv(db_path=db_path)
            self.assertEqual(fname, "social-ops-audit.csv")
            self.assertIn("text/csv", ctype)
            self.assertIn("license.activate", csv_text)
            self.assertIn("Starlight MCN", csv_text)


class TestMetricsCsvImporter(unittest.TestCase):
    def test_x_xhs_douyin_csv_autodetect_dryrun_and_merge(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db_path = Path(td) / "metrics.db"

            # 1. X Analytics English CSV
            x_csv = (
                "Post id,Date,Post text,Impressions,Likes,Replies,Bookmarks,Reposts\n"
                "19001,2026-12-10,Real yields stayed sticky into close,2.5k,120,14,45,19\n"
            )
            dry_x = metrics_import.import_metrics_csv(x_csv, platform="auto", dry_run=True, db_path=db_path)
            self.assertEqual(dry_x["platform"], "x")
            self.assertEqual(dry_x["row_count"], 1)
            self.assertEqual(dry_x["sample_rows"][0]["views"], 2500)
            self.assertEqual(dry_x["sample_rows"][0]["saves"], 45)

            live_x = metrics_import.import_metrics_csv(x_csv, platform="auto", dry_run=False, db_path=db_path)
            self.assertEqual(live_x["inserted_count"], 1)

            # 2. Xiaohongshu Chinese CSV with UTF-8 BOM + "万" unit + title merge into scheduled item
            state_db.schedule_content_item(
                platform="xiaohongshu",
                title="下班后整理桌面的一天",
                format_id="life_comic",
                scheduled_date="2026-12-11",
                db_path=db_path,
            )
            xhs_csv = (
                "\ufeff笔记标题,发布时间,阅读量,点赞,评论,收藏\n"
                "下班后整理桌面的一天,2026-12-11,1.5万,820,64,1200\n"
            )
            live_xhs = metrics_import.import_metrics_csv(xhs_csv, platform="auto", dry_run=False, db_path=db_path)
            self.assertEqual(live_xhs["platform"], "xiaohongshu")
            self.assertEqual(live_xhs["updated_count"], 1)
            self.assertEqual(live_xhs["inserted_count"], 0)
            xhs_items = state_db.list_calendar_items(platform="xiaohongshu", db_path=db_path)
            self.assertEqual(len(xhs_items), 1)
            self.assertEqual(xhs_items[0]["status"], "published")
            self.assertEqual(xhs_items[0]["views"], 15000)
            self.assertEqual(xhs_items[0]["saves"], 1200)

            # 3. Invalid empty CSV raises ValueError
            with self.assertRaises(ValueError):
                metrics_import.import_metrics_csv("", db_path=db_path)


class TestRenderQueuePool(unittest.TestCase):
    def test_bounded_pool_persistence_error_and_storage_diag(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            rt = Path(td) / "runtime"
            rt.mkdir(parents=True, exist_ok=True)
            db_path = rt / "state.db"
            (rt / "assets").mkdir(parents=True, exist_ok=True)
            (rt / "assets" / "sample.png").write_bytes(b"1234567890")

            def fake_exec(kind: str, payload: dict) -> dict:
                if payload.get("fail"):
                    raise RuntimeError("simulated chrome crash")
                return {"ok": True, "kind": kind, "rendered": 1}

            pool = render_queue.RenderQueuePool(max_workers=1, executor=fake_exec, db_path=db_path)
            j1 = pool.enqueue(platform="x", kind="x_card", payload={"main_post": "hello"})
            j2 = pool.enqueue(platform="xiaohongshu", kind="xhs_cards", payload={"fail": True})
            j3 = pool.enqueue(platform="douyin", kind="douyin_video", payload={"episode_id": "ep01", "voice": "zh-CN-YunxiNeural", "rate": "+28%"})
            self.assertTrue(pool.wait_idle(timeout=5.0))

            r1 = state_db.get_render_job(j1["id"], db_path=db_path)
            r2 = state_db.get_render_job(j2["id"], db_path=db_path)
            r3 = state_db.get_render_job(j3["id"], db_path=db_path)
            self.assertEqual(r1["status"], "done")
            self.assertEqual(r1["result"]["rendered"], 1)
            self.assertEqual(r2["status"], "error")
            self.assertIn("simulated chrome crash", r2["error_message"])
            self.assertEqual(r3["status"], "done")
            self.assertEqual(r3["result"]["kind"], "douyin_video")

            diag = render_queue.get_storage_diagnostics(rt)
            self.assertEqual(diag["assets_bytes"], 10)
            self.assertGreater(diag["total_bytes"], 10)


class TestOverseasPublishers(unittest.TestCase):
    def test_compliance_dryrun_and_mocked_tiktok_instagram_dispatch(self) -> None:
        import os

        # 1. Banned pattern blocked before any network call
        bad = overseas_publishers.dispatch_overseas_publish(
            platform="tiktok",
            caption="Use this hack for guaranteed viral growth",
            dry_run=True,
        )
        self.assertFalse(bad["ok"])
        self.assertFalse(bad["compliance"]["passed"])

        # 2. YouTube Shorts dry-run auto-appends #Shorts and defaults to private
        yt_dry = overseas_publishers.dispatch_overseas_publish(
            platform="youtube_shorts",
            title="Portable Espresso Field Test",
            caption="Real 20-bar pressure test",
            dry_run=True,
        )
        self.assertTrue(yt_dry["ok"])
        self.assertIn("#Shorts", yt_dry["preview"]["metadata"]["snippet"]["title"])
        self.assertEqual(yt_dry["preview"]["metadata"]["status"]["privacyStatus"], "private")

        # 3. Mocked live TikTok + Instagram Reels (with IN_PROGRESS -> FINISHED polling)
        ig_polls = {"count": 0}

        def fake_opener(req, timeout):
            if "open.tiktokapis.com" in req.full_url:
                return 200, {}, json.dumps({"data": {"publish_id": "tt_pub_999"}}).encode("utf-8")
            if req.full_url.endswith("/media"):
                return 200, {}, json.dumps({"id": "ig_container_123"}).encode("utf-8")
            if "/ig_container_123?fields=status_code" in req.full_url:
                ig_polls["count"] += 1
                st = "IN_PROGRESS" if ig_polls["count"] == 1 else "FINISHED"
                return 200, {}, json.dumps({"status_code": st}).encode("utf-8")
            if req.full_url.endswith("/media_publish"):
                return 200, {}, json.dumps({"id": "ig_post_456"}).encode("utf-8")
            raise AssertionError(f"Unexpected URL: {req.full_url}")

        orig_tt = os.environ.get("SOA_TIKTOK_ACCESS_TOKEN")
        orig_ig = os.environ.get("SOA_IG_ACCESS_TOKEN")
        orig_ig_uid = os.environ.get("SOA_IG_USER_ID")
        orig_yt = os.environ.get("SOA_YT_ACCESS_TOKEN")
        try:
            os.environ["SOA_TIKTOK_ACCESS_TOKEN"] = "tt_tok_test"
            os.environ["SOA_IG_ACCESS_TOKEN"] = "ig_tok_test"
            os.environ["SOA_IG_USER_ID"] = "178414000001"
            os.environ["SOA_YT_ACCESS_TOKEN"] = "yt_tok_test"

            tt_res = overseas_publishers.dispatch_overseas_publish(
                platform="tiktok",
                caption="Field test at 3000m elevation #espresso",
                media_url="https://cdn.example.com/reel.mp4",
                dry_run=False,
                opener=fake_opener,
            )
            self.assertTrue(tt_res["ok"])
            self.assertEqual(tt_res["external_id"], "tt_pub_999")

            ig_res = overseas_publishers.dispatch_overseas_publish(
                platform="instagram",
                caption="Minimal desk setup breakdown #workflow",
                media_url="https://cdn.example.com/reel.mp4",
                media_type="REELS",
                dry_run=False,
                ig_poll_interval=0,
                sleep_fn=lambda _: None,
                opener=fake_opener,
            )
            self.assertTrue(ig_res["ok"])
            self.assertEqual(ig_polls["count"], 2)
            self.assertEqual(ig_res["container_status"], "FINISHED")
            self.assertEqual(ig_res["creation_id"], "ig_container_123")
            self.assertEqual(ig_res["external_id"], "ig_post_456")

            # 4. Instagram ERROR container status aborts before media_publish
            def fake_ig_err_opener(req, timeout):
                if req.full_url.endswith("/media"):
                    return 200, {}, json.dumps({"id": "ig_container_bad"}).encode("utf-8")
                if "/ig_container_bad?fields=status_code" in req.full_url:
                    return 200, {}, json.dumps({"status_code": "ERROR"}).encode("utf-8")
                raise AssertionError(f"Should not publish failed container: {req.full_url}")

            ig_err = overseas_publishers.dispatch_overseas_publish(
                platform="instagram",
                caption="Corrupt video reel test",
                media_url="https://cdn.example.com/corrupt.mp4",
                media_type="REELS",
                dry_run=False,
                ig_poll_interval=0,
                sleep_fn=lambda _: None,
                opener=fake_ig_err_opener,
            )
            self.assertFalse(ig_err["ok"])
            self.assertEqual(ig_err["container_status"], "ERROR")

            # 5. YouTube Shorts real local MP4 binary upload + path-traversal rejection
            with tempfile.TemporaryDirectory() as td:
                rt = Path(td) / "runtime"
                mp4_dir = rt / "douyin" / "drafts" / "ep01" / "output"
                mp4_dir.mkdir(parents=True, exist_ok=True)
                mp4_file = mp4_dir / "video.mp4"
                mp4_file.write_bytes(b"\x00\x00\x00\x18ftypmp42FAKEVIDEO")

                with self.assertRaises(ValueError):
                    overseas_publishers.dispatch_overseas_publish(
                        platform="youtube_shorts",
                        title="Traversal attempt",
                        video_path="../../etc/passwd.mp4",
                        dry_run=True,
                        runtime_dir=rt,
                    )

                uploaded_payloads: list[bytes] = []

                def fake_yt_opener(req, timeout):
                    if req.get_method() == "POST" and "uploadType=resumable" in req.full_url:
                        return 200, {"Location": "https://upload.example.com/session/abc123"}, b""
                    if req.get_method() == "PUT" and req.full_url == "https://upload.example.com/session/abc123":
                        uploaded_payloads.append(req.data or b"")
                        return 200, {}, json.dumps({"id": "yt_vid_789"}).encode("utf-8")
                    raise AssertionError(f"Unexpected YouTube request: {req.get_method()} {req.full_url}")

                yt_res = overseas_publishers.dispatch_overseas_publish(
                    platform="youtube_shorts",
                    title="Real MP4 Upload Test",
                    caption="Uploaded from local runtime",
                    video_path="/media/douyin/drafts/ep01/output/video.mp4",
                    dry_run=False,
                    runtime_dir=rt,
                    opener=fake_yt_opener,
                )
                self.assertTrue(yt_res["ok"])
                self.assertEqual(yt_res["external_id"], "yt_vid_789")
                self.assertEqual(len(uploaded_payloads), 1)
                self.assertEqual(uploaded_payloads[0], b"\x00\x00\x00\x18ftypmp42FAKEVIDEO")
        finally:
            for k, v in (
                ("SOA_TIKTOK_ACCESS_TOKEN", orig_tt),
                ("SOA_IG_ACCESS_TOKEN", orig_ig),
                ("SOA_IG_USER_ID", orig_ig_uid),
                ("SOA_YT_ACCESS_TOKEN", orig_yt),
            ):
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


class TestWorkbenchRouteSecurityAndDomIntegrity(unittest.TestCase):
    def test_no_duplicate_html_ids_and_post_routes_not_exposed_on_get(self) -> None:
        import re
        from collections import Counter

        html = (REPO_ROOT / "web" / "static" / "index.html").read_text(encoding="utf-8")
        ids = re.findall(r'\bid="([^"]+)"', html)
        dups = {k: v for k, v in Counter(ids).items() if v > 1}
        self.assertEqual(dups, {}, f"Duplicate HTML IDs found in index.html: {dups}")

        # Verify all getElementById references across modular JS files exist in index.html
        html_id_set = set(ids)
        for js_name in ("app.js", "calendar_ui.js", "workspaces_ui.js", "commercial_ui.js"):
            js_text = (REPO_ROOT / "web" / "static" / js_name).read_text(encoding="utf-8")
            missing = sorted(set(re.findall(r'getElementById\(["\']([^"\']+)["\']\)', js_text)) - html_id_set)
            self.assertEqual(missing, [], f"Missing HTML IDs referenced by {js_name}: {missing}")

        # Verify modular script load order in index.html
        pos_rec = html.index('/static/draft_recovery.js')
        pos_app = html.index('/static/app.js')
        pos_cal = html.index('/static/calendar_ui.js')
        pos_ws = html.index('/static/workspaces_ui.js')
        pos_com = html.index('/static/commercial_ui.js')
        self.assertLess(pos_rec, pos_app)
        self.assertLess(pos_app, pos_cal)
        self.assertLess(pos_cal, pos_ws)
        self.assertLess(pos_ws, pos_com)

        srv = (REPO_ROOT / "web" / "server.py").read_text(encoding="utf-8")
        get_block = srv[srv.index("def do_GET"):srv.index("def do_POST")]
        for post_only in (
            "/api/publish/overseas/dispatch",
            "/api/render/enqueue",
            "/api/metrics/import",
            "/api/license/activate",
            "/api/assets/upload",
            "/api/assets/delete",
            "/api/plugins/toggle",
            "/api/scheduler/tick",
        ):
            self.assertNotIn(f'"{post_only}"', get_block, f"POST-only route {post_only} leaked into do_GET")

    def test_demo_server_overseas_dryrun_allowed_and_live_blocked(self) -> None:
        orig_demo = server.FORCE_DEMO_MODE
        server.FORCE_DEMO_MODE = True
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.WorkbenchHandler)
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            # GET on POST-only route must return 404, not bypass auth/execute
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                opener.open(f"http://127.0.0.1:{port}/api/render/enqueue", timeout=5)
            self.assertEqual(ctx.exception.code, 404)

            # Demo dry-run overseas dispatch succeeds
            req_dry = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/publish/overseas/dispatch",
                data=json.dumps({"platform": "youtube_shorts", "title": "Demo Clip", "dry_run": True}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with opener.open(req_dry, timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                body = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(body["ok"])
                self.assertTrue(body["dry_run"])

            # Demo live overseas dispatch is blocked with 403
            req_live = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/publish/overseas/dispatch",
                data=json.dumps({"platform": "youtube_shorts", "title": "Demo Clip", "dry_run": False}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx_live:
                opener.open(req_live, timeout=5)
            self.assertEqual(ctx_live.exception.code, 403)
        finally:
            httpd.shutdown()
            httpd.server_close()
            server.FORCE_DEMO_MODE = orig_demo

    def test_auth_method_aware_public_branding_and_team_user_crud(self) -> None:
        # 1. GET /api/branding is public, POST /api/branding is NOT public and admin-only
        self.assertTrue(auth.is_public_request("GET", "/api/branding"))
        self.assertFalse(auth.is_public_request("POST", "/api/branding"))
        self.assertFalse(auth.check_permission("viewer", "POST", "/api/branding"))
        self.assertFalse(auth.check_permission("operator", "POST", "/api/branding"))
        self.assertTrue(auth.check_permission("admin", "POST", "/api/branding"))
        self.assertFalse(auth.check_permission("viewer", "GET", "/api/auth/users"))
        self.assertFalse(auth.check_permission("operator", "GET", "/api/auth/users"))
        self.assertTrue(auth.check_permission("admin", "GET", "/api/auth/users"))

        # 2. User CRUD + last-admin / self-delete guards
        with tempfile.TemporaryDirectory() as td:
            users_yaml = Path(td) / "users.local.yaml"
            with self.assertRaises(ValueError):
                auth.upsert_user(username="ops_a", role="operator", password="short", path=users_yaml)

            adm = auth.upsert_user(username="boss", role="admin", display_name="主理人", password="AdminPassword123!", path=users_yaml)
            self.assertEqual(adm["role"], "admin")
            self.assertIsNotNone(auth.authenticate("boss", "AdminPassword123!", path=users_yaml))

            # Cannot demote or delete the last admin
            with self.assertRaises(ValueError):
                auth.upsert_user(username="boss", role="operator", path=users_yaml)
            with self.assertRaises(ValueError):
                auth.delete_user("boss", actor="other", path=users_yaml)

            ops = auth.upsert_user(username="ops_lily", role="operator", display_name="Lily", password="OpsPassword123!", path=users_yaml)
            self.assertEqual(ops["username"], "ops_lily")
            # Update role without changing password preserves login
            auth.upsert_user(username="ops_lily", role="viewer", display_name="Lily ReadOnly", password="", path=users_yaml)
            authed = auth.authenticate("ops_lily", "OpsPassword123!", path=users_yaml)
            self.assertIsNotNone(authed)
            self.assertEqual(authed["role"], "viewer")

            listed = auth.list_users(path=users_yaml)
            self.assertEqual({u["username"] for u in listed}, {"boss", "ops_lily"})
            self.assertTrue(all("password_hash" not in u for u in listed))

            # Live HTTP test: unauthenticated POST /api/branding -> 401; viewer GET /api/auth/users -> 403; admin -> 200
            orig_users_path = auth.USERS_CONFIG_PATH
            orig_demo = server.FORCE_DEMO_MODE
            auth.USERS_CONFIG_PATH = users_yaml
            server.FORCE_DEMO_MODE = False
            httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.WorkbenchHandler)
            port = httpd.server_address[1]
            t = threading.Thread(target=httpd.serve_forever, daemon=True)
            t.start()
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            try:
                # Unauthenticated GET /api/branding succeeds
                with opener.open(f"http://127.0.0.1:{port}/api/branding", timeout=5) as r_get:
                    self.assertEqual(r_get.status, 200)

                # Unauthenticated POST /api/branding is rejected with 401
                req_unauth = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/branding",
                    data=json.dumps({"name": "Hacked"}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with self.assertRaises(urllib.error.HTTPError) as ctx_401:
                    opener.open(req_unauth, timeout=5)
                self.assertEqual(ctx_401.exception.code, 401)

                # Viewer cookie rejected with 403 on GET /api/auth/users
                viewer_tok = auth.create_session_token("ops_lily", "viewer")
                req_v = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/auth/users",
                    headers={"Cookie": f"{auth.SESSION_COOKIE_NAME}={viewer_tok}"},
                )
                with self.assertRaises(urllib.error.HTTPError) as ctx_403:
                    opener.open(req_v, timeout=5)
                self.assertEqual(ctx_403.exception.code, 403)

                # Admin cookie succeeds on GET /api/auth/users
                admin_tok = auth.create_session_token("boss", "admin")
                req_a = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/auth/users",
                    headers={"Cookie": f"{auth.SESSION_COOKIE_NAME}={admin_tok}"},
                )
                with opener.open(req_a, timeout=5) as r_adm:
                    self.assertEqual(r_adm.status, 200)
                    payload = json.loads(r_adm.read().decode("utf-8"))
                    self.assertEqual(len(payload["users"]), 2)
            finally:
                httpd.shutdown()
                httpd.server_close()
                auth.USERS_CONFIG_PATH = orig_users_path
                server.FORCE_DEMO_MODE = orig_demo

    def test_workspace_backup_zip_preserves_plugins_json(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base_rt = Path(td) / "runtime"
            orig_base = workspaces.BASE_RUNTIME_DIR
            orig_reg = workspaces.REGISTRY_PATH
            orig_state_rt = state_db.RUNTIME_DIR
            orig_state_db = state_db.DEFAULT_DB_PATH
            try:
                workspaces.BASE_RUNTIME_DIR = base_rt
                workspaces.REGISTRY_PATH = base_rt / "workspaces.json"
                base_rt.mkdir(parents=True, exist_ok=True)
                workspaces.create_workspace("brand-plug", "Brand Plug")
                ws_rt, _ = workspaces.get_workspace_paths("brand-plug")
                plugins.toggle_plugin("tiktok", True, runtime_dir=ws_rt)
                plugins.toggle_plugin("youtube_shorts", True, runtime_dir=ws_rt)

                _, zbytes = workspaces.export_workspace_zip("brand-plug")
                restored = workspaces.import_workspace_zip(zbytes, target_slug="brand-plug-restored")
                self.assertIn("plugins.json", restored["restored_files"])
                restored_rt, _ = workspaces.get_workspace_paths("brand-plug-restored")
                self.assertEqual(plugins.list_plugins(runtime_dir=restored_rt)["enabled"], ["tiktok", "youtube_shorts"])
            finally:
                workspaces.BASE_RUNTIME_DIR = orig_base
                workspaces.REGISTRY_PATH = orig_reg
                state_db.RUNTIME_DIR = orig_state_rt
                state_db.DEFAULT_DB_PATH = orig_state_db

    def test_overseas_media_candidates_and_douyin_adaptation_endpoint(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            rt = Path(td) / "runtime"
            mp4_dir = rt / "douyin" / "drafts" / "ep_adapt" / "output"
            mp4_dir.mkdir(parents=True, exist_ok=True)
            (rt / "douyin" / "drafts" / "ep_adapt" / "episode.json").write_text(
                json.dumps(
                    {
                        "publish": {"title": "AI 实测拆解：30秒自动出片 #AI #AIGC #AI新星计划 #抖音前沿科技首发计划"},
                        "beats": [
                            {"headline": "痛点", "narration": "手动剪辑太耗时"},
                            {"headline": "方案", "narration": "用 Remotion 一次出片"},
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            (mp4_dir / "ep_adapt.mp4").write_bytes(b"\x00\x00\x00\x18ftypmp42TEST")

            cands = overseas_publishers.list_overseas_media_candidates(runtime_dir=rt)
            self.assertEqual(len(cands), 1)
            self.assertEqual(cands[0]["source"], "douyin_render")
            self.assertEqual(cands[0]["path"], "/media/douyin/drafts/ep_adapt/output/ep_adapt.mp4")

            adapted = overseas_publishers.adapt_douyin_episode_for_overseas(
                {
                    "id": "ep_adapt",
                    "publish": {"title": "AI 实测拆解：30秒自动出片 #AI #抖音前沿科技首发计划"},
                    "beats": [{"headline": "痛点", "narration": "手动剪辑太耗时"}],
                    "video_url": "/media/douyin/drafts/ep_adapt/output/ep_adapt.mp4",
                },
                "youtube_shorts",
            )
            self.assertTrue(adapted["ok"])
            self.assertIn("#Shorts", adapted["title"])
            self.assertNotIn("抖音前沿科技首发计划", adapted["title"])
            self.assertNotIn("抖音前沿科技首发计划", adapted["caption"])
            self.assertEqual(adapted["video_path"], "/media/douyin/drafts/ep_adapt/output/ep_adapt.mp4")
            self.assertTrue(adapted["compliance"]["passed"])

            # Verify HTTP /api/publish/overseas/status + /adapt via modular web.routes.commercial in Demo mode
            orig_demo = server.FORCE_DEMO_MODE
            server.FORCE_DEMO_MODE = True
            httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.WorkbenchHandler)
            port = httpd.server_address[1]
            t = threading.Thread(target=httpd.serve_forever, daemon=True)
            t.start()
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            try:
                with opener.open(f"http://127.0.0.1:{port}/api/publish/overseas/status", timeout=5) as resp:
                    st = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(isinstance(st.get("media_candidates"), list))
                    self.assertGreaterEqual(len(st["media_candidates"]), 1)

                req_ad = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/publish/overseas/adapt",
                    data=json.dumps(
                        {
                            "platform": "tiktok",
                            "episode": {
                                "id": "ep_demo",
                                "title": "AI Automation Breakdown #抖音前沿科技首发计划",
                                "beats": [{"headline": "Step 1", "narration": "Automate workflow"}],
                                "video_url": "/media/douyin/drafts/ep_demo/output/video.mp4",
                            },
                        }
                    ).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with opener.open(req_ad, timeout=5) as resp2:
                    ad_body = json.loads(resp2.read().decode("utf-8"))
                    self.assertTrue(ad_body["ok"])
                    self.assertEqual(ad_body["platform"], "tiktok")
                    self.assertIn("#AIWorkflow", ad_body["caption"])
            finally:
                httpd.shutdown()
                httpd.server_close()
                server.FORCE_DEMO_MODE = orig_demo


class TestPluggableDbAdapterAndWorkspaceContext(unittest.TestCase):
    def test_postgres_sql_translation_and_mock_adapter(self) -> None:
        from core import db_adapter

        # 1. URL masking hides password
        masked = db_adapter.mask_database_url("postgresql://soa:SuperSecret99@db.internal:5432/soa_prod")
        self.assertNotIn("SuperSecret99", masked)
        self.assertIn("soa:***@", masked)

        # 2. Dialect translation checks
        ddl_pg, ret_ddl = db_adapter.translate_sqlite_to_postgres("CREATE TABLE t (id INTEGER PRIMARY KEY AUTOINCREMENT, note TEXT DEFAULT 'what?')")
        self.assertIn("SERIAL PRIMARY KEY", ddl_pg)
        self.assertIn("'what?'", ddl_pg)
        self.assertFalse(ret_ddl)

        upd_pg, _ = db_adapter.translate_sqlite_to_postgres("UPDATE content_items SET views = MAX(views, ?), title = ? WHERE id = ?")
        self.assertIn("GREATEST(views, %s)", upd_pg)
        self.assertEqual(upd_pg.count("%s"), 3)

        ign_pg, ret_ign = db_adapter.translate_sqlite_to_postgres("INSERT OR IGNORE INTO reply_dedupe (platform, target_url) VALUES (?, ?)")
        self.assertTrue(ign_pg.startswith("INSERT INTO reply_dedupe"))
        self.assertIn("ON CONFLICT DO NOTHING", ign_pg)
        self.assertFalse(ret_ign)

        ins_pg, ret_ins = db_adapter.translate_sqlite_to_postgres("INSERT INTO audit_logs (actor) VALUES (?)")
        self.assertTrue(ret_ins)
        self.assertTrue(ins_pg.endswith("RETURNING id"))

        # 3. Mock DB-API 2.0 PostgreSQL connection verifies schema isolation + dict rows + lastrowid
        executed: list[tuple[str, tuple]] = []

        class _MockCursor:
            def __init__(self) -> None:
                self.description = [("id",), ("actor",)]
                self.rowcount = 1
                self._rows: list[tuple] = []

            def execute(self, sql: str, params: tuple = ()) -> None:
                executed.append((sql, params))
                if "RETURNING id" in sql:
                    self._rows = [(42,)]
                elif sql.strip().upper().startswith("SELECT"):
                    self._rows = [(42, "admin")]

            def fetchone(self):
                return self._rows.pop(0) if self._rows else None

            def fetchall(self):
                out = list(self._rows)
                self._rows.clear()
                return out

            def close(self) -> None:
                pass

        class _MockConn:
            def cursor(self):
                return _MockCursor()

            def commit(self) -> None:
                pass

            def rollback(self) -> None:
                pass

            def close(self) -> None:
                pass

        conn = db_adapter.connect(
            Path("/tmp/unused.db"),
            workspace_slug="brand-alpha",
            database_url="postgresql://u:p@localhost:5432/soa",
            pg_connector=lambda _url: _MockConn(),
        )
        try:
            self.assertEqual(conn.schema, "soa_brand_alpha")
            self.assertTrue(any('CREATE SCHEMA IF NOT EXISTS "soa_brand_alpha"' in s for s, _ in executed))
            self.assertTrue(any('SET search_path TO "soa_brand_alpha", public' in s for s, _ in executed))
            cur = conn.execute("INSERT INTO audit_logs (actor) VALUES (?)", ("admin",))
            self.assertEqual(cur.lastrowid, 42)
            row = conn.execute("SELECT id, actor FROM audit_logs WHERE id = ?", (42,)).fetchone()
            self.assertEqual(row, {"id": 42, "actor": "admin"})
        finally:
            conn.close()

    def test_request_scoped_workspace_context_and_render_pool_default_db_path(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base_rt = Path(td) / "runtime"
            orig_base = workspaces.BASE_RUNTIME_DIR
            orig_reg = workspaces.REGISTRY_PATH
            orig_state_rt = state_db.RUNTIME_DIR
            orig_state_db = state_db.DEFAULT_DB_PATH
            orig_demo = server.FORCE_DEMO_MODE
            try:
                workspaces.BASE_RUNTIME_DIR = base_rt
                workspaces.REGISTRY_PATH = base_rt / "workspaces.json"
                base_rt.mkdir(parents=True, exist_ok=True)
                state_db.RUNTIME_DIR = base_rt
                state_db.DEFAULT_DB_PATH = base_rt / "state.db"
                server.FORCE_DEMO_MODE = False

                workspaces.create_workspace("ws-alpha", "Alpha Brand")
                workspaces.create_workspace("ws-beta", "Beta Brand")

                # Schedule distinct items via workspace_context WITHOUT mutating global DEFAULT_DB_PATH
                with workspaces.workspace_context("ws-alpha"):
                    state_db.schedule_content_item(platform="x", title="Alpha Only Post", scheduled_date="2026-12-20")
                with workspaces.workspace_context("ws-beta"):
                    state_db.schedule_content_item(platform="x", title="Beta Only Post", scheduled_date="2026-12-21")
                    # Also verify RenderQueuePool with db_path=None resolves state_db.get_db_path() cleanly
                    pool = render_queue.RenderQueuePool(max_workers=1, executor=lambda k, p: {"ok": True, "kind": k})
                    job = pool.enqueue(platform="x", kind="x_card", payload={"main_post": "ctx test"})
                    self.assertTrue(pool.wait_idle(timeout=5.0))
                    saved_job = state_db.get_render_job(job["id"])
                    self.assertEqual(saved_job["status"], "done")

                # Global default remains unchanged
                self.assertEqual(state_db.get_db_path(), base_rt / "state.db")

                # Live HTTP check: X-SOA-Workspace header isolates concurrent requests & /health reports db_backend
                httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.WorkbenchHandler)
                port = httpd.server_address[1]
                t = threading.Thread(target=httpd.serve_forever, daemon=True)
                t.start()
                opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                try:
                    with opener.open(f"http://127.0.0.1:{port}/health", timeout=5) as rh:
                        h = json.loads(rh.read().decode("utf-8"))
                        self.assertEqual(h["db_backend"], "sqlite")
                        self.assertTrue(h["workspace_context_supported"])

                    req_a = urllib.request.Request(
                        f"http://127.0.0.1:{port}/api/calendar?month=2026-12",
                        headers={"X-SOA-Workspace": "ws-alpha"},
                    )
                    with opener.open(req_a, timeout=5) as ra:
                        items_a = json.loads(ra.read().decode("utf-8"))["items"]
                        self.assertEqual([i["title"] for i in items_a], ["Alpha Only Post"])

                    req_b = urllib.request.Request(
                        f"http://127.0.0.1:{port}/api/calendar?month=2026-12",
                        headers={"X-SOA-Workspace": "ws-beta"},
                    )
                    with opener.open(req_b, timeout=5) as rb:
                        items_b = json.loads(rb.read().decode("utf-8"))["items"]
                        self.assertEqual([i["title"] for i in items_b], ["Beta Only Post"])

                    req_bad = urllib.request.Request(
                        f"http://127.0.0.1:{port}/api/calendar?month=2026-12",
                        headers={"X-SOA-Workspace": "nonexistent-ws"},
                    )
                    with self.assertRaises(urllib.error.HTTPError) as ctx_404:
                        opener.open(req_bad, timeout=5)
                    self.assertEqual(ctx_404.exception.code, 404)
                finally:
                    httpd.shutdown()
                    httpd.server_close()
            finally:
                workspaces.BASE_RUNTIME_DIR = orig_base
                workspaces.REGISTRY_PATH = orig_reg
                state_db.RUNTIME_DIR = orig_state_rt
                state_db.DEFAULT_DB_PATH = orig_state_db
                server.FORCE_DEMO_MODE = orig_demo

    def test_smoke_stack_cli_self_test_passes(self) -> None:
        import importlib.util

        spec = importlib.util.spec_from_file_location("smoke_stack", str(REPO_ROOT / "scripts" / "smoke_stack.py"))
        mod = importlib.util.module_from_spec(spec)
        assert spec and spec.loader
        spec.loader.exec_module(mod)

        orig_demo = server.FORCE_DEMO_MODE
        server.FORCE_DEMO_MODE = True
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.WorkbenchHandler)
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        try:
            res = mod.run_smoke_suite(f"http://127.0.0.1:{port}")
            self.assertTrue(res["ok"], f"Smoke checks failed: {res}")
            self.assertGreaterEqual(res["passed"], 18)
        finally:
            httpd.shutdown()
            httpd.server_close()
            server.FORCE_DEMO_MODE = orig_demo


class TestWorkspaceBackupScript(unittest.TestCase):
    def test_backup_exports_all_workspaces_and_prunes_expired(self) -> None:
        import importlib.util

        spec = importlib.util.spec_from_file_location("backup_workspaces", str(REPO_ROOT / "scripts" / "backup_workspaces.py"))
        mod = importlib.util.module_from_spec(spec)
        assert spec and spec.loader
        spec.loader.exec_module(mod)

        with tempfile.TemporaryDirectory() as td:
            base_rt = Path(td) / "runtime"
            out_dir = Path(td) / "backups"
            old_dir = out_dir / "2026-11-01"
            old_dir.mkdir(parents=True, exist_ok=True)
            (old_dir / "old.zip").write_bytes(b"old")

            orig_base = workspaces.BASE_RUNTIME_DIR
            orig_reg = workspaces.REGISTRY_PATH
            try:
                workspaces.BASE_RUNTIME_DIR = base_rt
                workspaces.REGISTRY_PATH = base_rt / "workspaces.json"
                base_rt.mkdir(parents=True, exist_ok=True)
                workspaces.create_workspace("brand-backup", "Brand Backup")

                res = mod.run_backup(out_dir, keep_days=14, today="2026-12-13")
                self.assertTrue(res["ok"])
                self.assertEqual(len(res["exported"]), 2)
                self.assertEqual(res["pruned"], ["2026-11-01"])
                self.assertFalse(old_dir.exists())
                for zp in res["exported"]:
                    self.assertTrue(Path(zp).is_file())
            finally:
                workspaces.BASE_RUNTIME_DIR = orig_base
                workspaces.REGISTRY_PATH = orig_reg


if __name__ == "__main__":
    unittest.main()
