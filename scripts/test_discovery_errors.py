import contextlib
import io
import json
import os
import shlex
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import requests

from scripts import refresh_personalities as refresh


class DiscoveryErrorTests(unittest.TestCase):
    def test_creation_validation_accepts_a_draft_with_errors_but_not_an_unexplained_empty_search(self):
        workflow = (Path(__file__).resolve().parents[1] / ".github/workflows/create-personality.yml").read_text()
        step = workflow.split("- name: Validate episodes or retain incomplete discovery for review", 1)[1]
        command = " ".join(line.strip() for line in step.split("run: >-", 1)[1].split("\n\n", 1)[0].splitlines())
        executable, flag, code = shlex.split(command)
        self.assertEqual((executable, flag), ("python", "-c"))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            feeds = root / "data/v1/personalities"
            feeds.mkdir(parents=True)
            for episodes, errors, expected in [(1, 2, 0), (0, 2, 0), (0, 0, 1)]:
                (feeds / "qa.json").write_text(json.dumps({"episodes": [{}] * episodes}))
                (root / "discovery-report.json").write_text(json.dumps({"errorCount": errors}))
                result = subprocess.run([sys.executable, "-c", code], cwd=root,
                                        env={**os.environ, "PERSONALITY_ID": "qa", "RUNNER_TEMP": directory},
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, expected, result.stderr)

    def run_refresh(self, index_status=200, apple_status=429):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        config = root / "config.json"
        config.write_text(json.dumps({"personalities": [{"id": "rob-pike", "name": "Rob Pike"}]}))
        feeds = root / "personalities"
        feeds.mkdir()
        (feeds / "rob-pike.json").write_text(json.dumps({"episodes": [{
            "guid": "previous", "title": "Previous interview with Rob Pike", "audio_url": "https://example.com/previous.mp3",
            "pub_date": "2020-01-01T00:00:00Z", "language": "en",
        }]}))
        report = root / "report.json"
        def send(_session, request, **_kwargs):
            apple = request.url.startswith("https://itunes.apple.com")
            response = requests.Response()
            response.status_code = apple_status if apple else index_status
            response.reason = "Too Many Requests" if response.status_code == 429 else "OK"
            response.headers["Retry-After"] = "46" if apple else "2078"
            response.url = request.url
            response.request = request
            payload = {"results": []} if apple else {"status": "true", "items": [{
                "guid": "new", "title": "An interview with Rob Pike", "feedTitle": "Go Time", "duration": 900,
                "enclosureUrl": "https://example.com/new.mp3", "datePublished": int(datetime.now(timezone.utc).timestamp()),
                "feedLanguage": "en", "feedUrl": "https://example.com/feed",
            }]}
            response._content = json.dumps(payload if response.status_code == 200 else {"private": "provider response body"}).encode()
            return response
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.object(refresh, "CONFIG_PATH", config), patch.object(refresh, "PERSON_DIR", feeds), \
             patch.object(refresh, "INDEX_PATH", root / "index.json"), patch.object(refresh, "ART_DIR", root / "art"), \
             patch.dict(os.environ, {"PODCASTINDEX_KEY": "test-key", "PODCASTINDEX_SECRET": "test-secret",
                                     "GITHUB_ACTIONS": "false", "PODGOD_ACTIVITY_TOKEN": ""}), \
             patch("sys.argv", ["refresh", "--since", "48h", "--error-report", str(report)]), \
             patch.object(requests.Session, "send", send), \
             contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            status = refresh.main()
        return status, json.loads(report.read_text()), json.loads((feeds / "rob-pike.json").read_text()), stdout.getvalue()

    def test_partial_discovery_succeeds_keeps_old_and_new_results_and_reports_apple_429_in_red(self):
        status, report, feed, output = self.run_refresh()
        self.assertEqual(status, 0)
        self.assertEqual({episode["guid"] for episode in feed["episodes"]}, {"previous", "new"})
        self.assertEqual(report["errorCount"], 1)
        self.assertEqual(report["errors"][0], {
            "personalityId": "rob-pike", "personalityName": "Rob Pike", "provider": "Apple Podcasts",
            "query": "Rob Pike", "status": 429, "reason": "Too Many Requests", "retryAfter": "46",
        })
        self.assertIn("::error title=Podcast discovery report::1 podcast discovery error.", output)
        self.assertIn("HTTP 429 — Too Many Requests", output)
        self.assertNotIn("provider response body", output)

    def test_both_catalogs_limited_still_succeeds_and_preserves_existing_episodes(self):
        status, report, feed, output = self.run_refresh(index_status=429)
        self.assertEqual(status, 0)
        self.assertEqual([episode["guid"] for episode in feed["episodes"]], ["previous"])
        self.assertEqual(report["errorCount"], 2)
        self.assertEqual({error["provider"] for error in report["errors"]}, {"Apple Podcasts", "Podcast Index"})
        self.assertIn("Retry-After: 2078", output)

    def test_successful_empty_search_emits_a_zero_error_report(self):
        status, report, _feed, output = self.run_refresh(apple_status=200)
        self.assertEqual(status, 0)
        self.assertEqual(report["errorCount"], 0)
        self.assertIn("::notice title=Podcast discovery report::0 podcast discovery errors.", output)
        self.assertNotIn("::error", output)

    def test_403_503_timeouts_and_annotation_characters_are_reported_without_leaking_urls(self):
        session = refresh.DiscoverySession()
        session.personality_name = "Rob\nPike%"
        response = requests.Response()
        response.status_code = 503
        with patch.object(requests.Session, "request", return_value=response):
            session.get("https://api.podcastindex.org/private?secret=never-log")
        with patch.object(requests.Session, "request", side_effect=requests.Timeout("secret failure text")):
            with self.assertRaises(requests.Timeout):
                session.get("https://itunes.apple.com/search")
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            session.report()
        self.assertIn("HTTP 503 — Service Unavailable", output.getvalue())
        self.assertIn("Request timed out", output.getvalue())
        self.assertIn("Rob%0APike%25", output.getvalue())
        self.assertNotIn("never-log", output.getvalue())
        self.assertNotIn("secret failure text", output.getvalue())


if __name__ == "__main__":
    unittest.main()
