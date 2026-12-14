import unittest
from datetime import UTC, datetime
from urllib.parse import parse_qs, urlparse

from oss_evidence import collect, markdown, repository

NOW = datetime(2026, 6, 1, tzinfo=UTC)


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.meta = dict(private=False, full_name="org/tool", fork=False, archived=False,
                         stargazers_count=7, forks_count=2, license={"spdx_id": "MIT"})
        self.incomplete = False
        self.queries = []

    def get(self, url):
        path = urlparse(url).path
        params = parse_qs(urlparse(url).query)
        if path == "/repos/org/tool":
            return self.meta
        if path == "/users/dev":
            return {"login": "dev"}
        if path.endswith("/contents"):
            return [{"name": "README.md"}]
        if path.endswith("/commits"):
            return [{"sha": "123abc"}] * (100 if params["page"] == ["1"] else 1)
        if path.endswith("/releases"):
            return [dict(draft=False, prerelease=pre, tag_name="v1+test",
                         published_at=date + "T00:00:00Z")
                    for date, pre in [("2026-05-10", False), ("2026-05-11", True),
                                      ("2025-01-01", False), ("2026-06-02", False)]]
        if path == "/search/issues":
            q = params["q"][0]
            self.queries.append(q)
            n = 0 if "dev" in q else 1
            return dict(incomplete_results=self.incomplete, total_count=n,
                        items=[{"number": 42}] if n else [])
        self.fail(url)

    def brief(self):
        return collect("org/tool", "dev", 30, get=self.get, now=NOW)

    def test_pagination_and_release_window(self):
        m = self.brief()["metrics"]
        self.assertEqual(m["Default-branch commits"]["value"], 101)
        self.assertEqual(m["Stable releases"]["value"], 1)
        self.assertTrue(m["Stable releases"]["examples"][0].endswith("v1%2Btest"))

    def test_attribution(self):
        text = markdown(self.brief())
        self.assertIn("No matching merged PRs", text)
        self.assertIn("org/tool/issues/42", text)
        self.assertIn("org/tool/pull/42", text)
        self.assertIn("reviewed-by:dev merged:2026-05-02T00:00:00Z..2026-06-01T00:00:00Z",
                      self.queries[-1])

    def test_missing_license_and_fork(self):
        self.meta.update(license=None, fork=True)
        text = markdown(self.brief())
        self.assertIn("Fork detected", text)
        self.assertIn("Unverified", text)

    def test_partial_search(self):
        self.incomplete = True
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.brief()

    def test_private_or_moved(self):
        for change in [dict(private=True), dict(private=False, full_name="org/moved")]:
            self.meta.update(change)
            with self.assertRaises(ValueError):
                self.brief()

    def test_input(self):
        self.assertEqual(repository("https://github.com/org/tool/"), "org/tool")
        for bad in ["org/..", "org/tool?x", "http://evil.test/a", "org/tool/issues"]:
            with self.assertRaises(ValueError):
                repository(bad)
        for args in [("org/tool", "a b", 10), ("org/tool", "dev", 0)]:
            with self.assertRaises(ValueError):
                collect(*args, get=self.get)

    def test_no_handle(self):
        data = collect("org/tool", get=self.get, now=NOW)
        self.assertEqual(len(self.queries), 2)
        self.assertIn("[handle]", markdown(data))
