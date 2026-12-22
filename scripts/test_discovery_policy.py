import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import requests

from scripts import refresh_personalities as refresh


class DiscoveryPolicyTests(unittest.TestCase):
    def run_refresh(self, policy=None, status=200, only=None, token="test-policy-token"):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        config = root / "config.json"
        config.write_text(json.dumps({"personalities": [
            {"id": "alexander-stepanov", "name": "Alexander Stepanov", "review_pending": True,
             "hosted_podcasts": [{"id": "blocked-show", "title": "Blocked Show",
                                  "feed_urls": ["https://example.com/blocked-rss"]}]},
            {"id": "rob-pike", "name": "Rob Pike", "review_pending": True},
        ]}))
        feeds = root / "personalities"
        feeds.mkdir()
        for pid in ["alexander-stepanov", "rob-pike"]:
            (feeds / f"{pid}.json").write_text(json.dumps({"id": pid, "episodes": []}))
        index = root / "index.json"
        index.write_text(json.dumps({"version": 1, "personalities": []}))
        before = {path: path.read_bytes() for path in [index, *feeds.iterdir()]}
        report = root / "report.json"
        urls = []

        def send(_session, request, **_kwargs):
            urls.append(request.url)
            response = requests.Response()
            response.request = request
            response.url = request.url
            if request.url == refresh.DISCOVERY_POLICY_URL:
                self.assertEqual(request.headers["Authorization"], "Bearer test-policy-token")
                response.status_code = status
                payload = policy if policy is not None else {
                    "version": 1, "excludedPersonalityIds": ["alexander-stepanov"],
                }
            else:
                self.assertNotEqual(request.headers.get("Authorization"), "Bearer test-policy-token")
                response.status_code = 200
                payload = {"results": []} if "itunes.apple.com" in request.url else {"status": "true", "items": []}
            response._content = json.dumps(payload).encode()
            return response

        stdout = io.StringIO()
        args = ["refresh", "--since", "48h", "--error-report", str(report)]
        if only:
            args += ["--only", only]
        with patch.object(refresh, "CONFIG_PATH", config), patch.object(refresh, "PERSON_DIR", feeds), \
             patch.object(refresh, "INDEX_PATH", index), patch.object(refresh, "ART_DIR", root / "art"), \
             patch.dict(os.environ, {"PODCASTINDEX_KEY": "test-key", "PODCASTINDEX_SECRET": "test-secret",
                                     "PODGOD_ACTIVITY_TOKEN": token, "GITHUB_ACTIONS": "true"}), \
             patch("sys.argv", args), patch.object(requests.Session, "send", send), \
             contextlib.redirect_stdout(stdout):
            code = refresh.main()
        return code, json.loads(report.read_text()), urls, stdout.getvalue(), before

    def test_daily_search_skips_closed_people_in_both_catalogs_and_hosted_feeds_but_searches_drafts(self):
        code, report, urls, output, before = self.run_refresh()
        self.assertEqual(code, 0)
        self.assertEqual(report["errorCount"], 0)
        self.assertEqual(urls[0], refresh.DISCOVERY_POLICY_URL)
        self.assertEqual(len(urls), 3)
        self.assertTrue(any("api.podcastindex.org" in url and "Rob" in url for url in urls))
        self.assertTrue(any("itunes.apple.com" in url and "Rob" in url for url in urls))
        self.assertFalse(any("Stepanov" in url or "blocked-rss" in url for url in urls))
        self.assertIn("alexander-stepanov: skipped (No Podcast Appearances)", output)
        for path, original in before.items():
            if path.name == "alexander-stepanov.json":
                self.assertEqual(path.read_bytes(), original)
        self.assertNotIn("test-policy-token", output)

    def test_explicit_backfill_cannot_search_a_closed_person(self):
        code, report, urls, output, _before = self.run_refresh(only="alexander-stepanov")
        self.assertEqual(code, 0)
        self.assertEqual(report["errorCount"], 0)
        self.assertEqual(urls, [refresh.DISCOVERY_POLICY_URL])
        self.assertIn("skipped (No Podcast Appearances)", output)

    def test_failed_policy_check_makes_no_provider_calls_and_keeps_feeds_and_run_successful(self):
        for status in [401, 429, 503]:
            with self.subTest(status=status):
                code, report, urls, output, before = self.run_refresh(status=status)
                self.assertEqual(code, 0)
                self.assertEqual(urls, [refresh.DISCOVERY_POLICY_URL])
                self.assertEqual(report["errorCount"], 1)
                self.assertEqual(report["errors"][0]["status"], status)
                self.assertEqual(report["errors"][0]["provider"], "POD GOD search policy")
                self.assertIn("::error title=Podcast discovery report::", output)
                for path, original in before.items():
                    self.assertEqual(path.read_bytes(), original)

    def test_invalid_policy_cannot_silently_enable_everyone(self):
        for policy in [{}, [], {"version": 1, "excludedPersonalityIds": "alexander-stepanov"},
                       {"version": True, "excludedPersonalityIds": []},
                       {"version": 1, "excludedPersonalityIds": [None]}]:
            with self.subTest(policy=policy):
                code, report, urls, output, _before = self.run_refresh(policy=policy)
                self.assertEqual(code, 0)
                self.assertEqual(urls, [refresh.DISCOVERY_POLICY_URL])
                self.assertEqual(report["errorCount"], 1)
                self.assertIn("all searches were skipped", output)

    def test_missing_job_token_is_reported_instead_of_searching_without_a_status_check(self):
        code, report, urls, output, _before = self.run_refresh(token="")
        self.assertEqual(code, 0)
        self.assertEqual(urls, [])
        self.assertEqual(report["errorCount"], 1)
        self.assertIn("::error title=Podcast discovery report::", output)


if __name__ == "__main__":
    unittest.main()
