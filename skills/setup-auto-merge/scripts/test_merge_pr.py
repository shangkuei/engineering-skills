"""Tests for merge_pr.py: the rules against a fake service, and the GitHub adapter against a fake `gh`."""
import contextlib, copy, io, json, os, subprocess, sys, tempfile, unittest
from dataclasses import replace
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import merge_pr as m

SHA, OLD = "a1b2c3d4e5" + "0" * 30, "f" * 40
BOT = "reviewer[bot]"
SETTINGS = {"service": "fake", "base": "main", "checks": ["test"],
            "reviewer": {"login": BOT, "clean": "No major issues"}, "human_only": ["AGENTS.md", ".github/"]}
GOOD = m.PullRequest(
    is_open=True, draft=False, title="feat: add export", body="## Summary\n\nAdds export.\n\nMore.\n", author="dev",
    base="main", head=SHA, contains_base_tip=True, unresolved_threads=0, files=["src/a.py"],
    checks={"test": "success", "docs": "skipped"}, statements=[(BOT, f"No major issues. Reviewed `{SHA[:10]}`", None)])


class Rules(unittest.TestCase):
    def refused(self, expect, **change):
        reasons = m.refusals(replace(GOOD, **change), SETTINGS, SHA)
        self.assertEqual(len(reasons), 1, reasons)
        self.assertIn(expect, reasons[0])

    def allowed(self, **change):
        self.assertEqual(m.refusals(replace(GOOD, **change), SETTINGS, SHA), [])

    def test_good_pull_request_passes(self):
        self.allowed()

    def test_state(self):
        self.refused("not open", is_open=False)
        self.refused("draft", draft=True)
        self.refused("targets dev", base="dev")

    def test_title_markers_but_not_ordinary_words(self):
        for title in ("WIP: x", "feat: x (do not merge)", "[Draft] x", "draft: x"):
            self.refused("not ready", title=title)
        for title in ("feat: open drafted summaries", "docs: draft guide", "fix: wipe cache"):
            self.allowed(title=title)

    def test_branch_must_contain_the_base_tip(self):
        self.refused("behind main", contains_base_tip=False)

    def test_moved_head_is_refused_even_when_the_new_head_was_reviewed(self):
        reasons = m.refusals(replace(GOOD, head=OLD), SETTINGS, SHA)
        self.assertTrue(any("head is now" in r for r in reasons), reasons)

    def test_required_check_must_have_succeeded(self):
        for state in ("pending", "failed", "skipped"):
            self.refused(f"test is {state}", checks={"test": state})
        self.refused("test is missing", checks={})

    def test_other_checks_may_be_pending_but_not_failed(self):
        self.refused("lint failed", checks={"test": "success", "lint": "failed"})
        self.allowed(checks={"test": "success", "lint": "pending"})

    def test_review_must_name_this_commit(self):
        self.refused("has not reviewed", statements=[])
        self.refused("has not reviewed", statements=[(BOT, f"No major issues. Reviewed `{OLD[:10]}`", None)])
        self.refused("has not reviewed", statements=[(BOT, "No major issues", None)])
        self.refused("has not reviewed", statements=[(BOT, f"No major issues {SHA[:7]}", None)])
        self.allowed(statements=[(BOT, "No major issues", SHA)])

    def test_a_review_of_another_commit_does_not_count_for_a_commit_it_mentions(self):
        self.refused("has not reviewed", statements=[(BOT, f"No major issues {SHA}", OLD)])

    def test_only_the_reviewer_can_give_the_verdict(self):
        self.refused("has not reviewed", statements=[("dev", f"No major issues {SHA}", None)])
        self.refused("also opened", author=BOT)

    def test_latest_word_on_the_commit_wins(self):
        clean, findings = (BOT, f"No major issues {SHA}", None), (BOT, "Some suggestions", SHA)
        self.refused("not clean", statements=[clean, findings])
        self.allowed(statements=[findings, clean])

    def test_open_discussion(self):
        self.refused("ann requested changes", changes_requested=["ann"])
        self.refused("2 unresolved", unresolved_threads=2)

    def test_human_only_paths(self):
        for path in ("AGENTS.md", ".github/workflows/ci.yml"):
            self.refused("human-only", files=["src/a.py", path])
        self.allowed(files=["docs/AGENTS.md", "x.github/a", "AGENTS.md.bak"])

    def test_every_reason_is_reported(self):
        self.assertEqual(len(m.refusals(replace(GOOD, draft=True, unresolved_threads=1), SETTINGS, SHA)), 2)


class Summary(unittest.TestCase):
    def test_first_paragraph_without_template_comments(self):
        body = "## Summary\r\n\r\n<!-- What changed -->\r\n\r\nAdds export\r\nto CSV.\r\n\r\nDetails.\r\n## Evidence\r\nx"
        self.assertEqual(m.summary_paragraph(body), "Adds export\nto CSV.")

    def test_missing_or_empty_summary_is_refused(self):
        for body in ("", "Adds export.", "## Summary\n\n<!-- x -->\n\n## Evidence\n\nran tests"):
            with self.assertRaises(m.Unreadable):
                m.summary_paragraph(body)


class FakeService:
    def __init__(self, pr=GOOD, read_error=None, merge_error=None):
        self.pr, self.read_error, self.merge_error, self.merges = pr, read_error, merge_error, []

    def read(self, repo, number):
        if self.read_error:
            raise self.read_error
        return self.pr

    def merge(self, *args):
        self.merges.append(args)
        if self.merge_error:
            raise self.merge_error
        return "c" * 40


class Run(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = os.path.join(tmp.name, "merge-pr.json")
        self.write({"acme/billing": SETTINGS})
        patch = mock.patch.dict(m.SERVICES, {"fake": None})
        patch.start()
        self.addCleanup(patch.stop)

    def write(self, data):
        with open(self.path, "w") as f:
            f.write(data if isinstance(data, str) else json.dumps(data))

    def run_with(self, service, repo="acme/billing"):
        return m.run(repo, 7, SHA, self.path, {"fake": lambda: service})

    def test_merges_the_checked_commit_with_title_and_summary(self):
        service = FakeService()
        self.assertEqual(self.run_with(service), ("c" * 40, []))
        self.assertEqual(service.merges, [("acme/billing", 7, SHA, "feat: add export (#7)", "Adds export.")])

    def test_nothing_is_merged_when_a_rule_fails_or_cannot_be_read(self):
        for service in (FakeService(replace(GOOD, draft=True)), FakeService(replace(GOOD, body="")),
                        FakeService(read_error=m.Unreadable("offline")), FakeService(read_error=KeyError("head"))):
            merged, reasons = self.run_with(service)
            self.assertIsNone(merged)
            self.assertEqual(len(reasons), 1)
            self.assertEqual(service.merges, [])

    def test_head_that_moves_before_the_merge_is_reported_as_not_merged(self):
        merged, reasons = self.run_with(FakeService(merge_error=m.Unreadable("409 Head branch was modified")))
        self.assertIsNone(merged)
        self.assertIn("409", reasons[0])

    def test_unlisted_repository(self):
        service = FakeService()
        self.assertIn("no entry", self.run_with(service, "acme/other")[1][0])
        self.assertEqual(service.merges, [])

    def test_bad_settings_never_loosen_a_rule(self):
        bad = {"service": "nope", "base": "", "checks": [], "reviewer": {"login": BOT, "clean": ""}, "human_only": "x"}
        for key, value in bad.items():
            self.write({"acme/billing": {**SETTINGS, key: value}})
            self.assertIn(key, self.run_with(FakeService())[1][0])
            missing = copy.deepcopy(SETTINGS)
            del missing[key]
            self.write({"acme/billing": missing})
            self.assertIn(key, self.run_with(FakeService())[1][0])
        for text in ("not json", "[]", '{"acme/billing": []}'):
            self.write(text)
            self.assertIsNone(self.run_with(FakeService())[0])


class Main(unittest.TestCase):
    def call(self, argv, result=("c" * 40, [])):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(m, "run", return_value=result) as run, contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(err):
            return m.main(argv), out.getvalue(), err.getvalue(), run.called

    def test_only_a_merge_prints_merged_and_exits_0(self):
        self.assertEqual(self.call(["a/b", "7", SHA])[:2], (0, f"merged {'c' * 40}\n"))
        code, out, err, _ = self.call(["a/b", "7", SHA], (None, ["x", "y"]))
        self.assertEqual((code, out, err), (1, "", "refused: x\nrefused: y\n"))

    def test_bad_arguments_never_reach_the_service(self):
        for argv in ([], ["a/b", "7"], ["a/b", "7", SHA[:10]], ["a/b/c", "7", SHA], ["a/b", "x", SHA],
                     ["a/b", "7", SHA, "--admin"], ["a/b", "7\n", SHA]):
            code, _, _, called = self.call(argv)
            self.assertEqual((code, called), (2, False), argv)


class FakeGh:
    """Answers `gh api` calls by path, and records them."""
    def __init__(self, **change):
        user = {"login": BOT}
        self.answers = {
            "repos/a/b/pulls/7": {"state": "open", "draft": False, "title": "feat: x", "body": "## Summary\n\nX.",
                                  "user": {"login": "dev"}, "base": {"ref": "rel/1"}, "head": {"sha": SHA},
                                  "changed_files": 2},
            "repos/a/b/pulls/7/files": [[{"filename": "a"}], [{"filename": "new", "previous_filename": "old"}]],
            "repos/a/b/pulls/7/reviews": [[]],
            "repos/a/b/issues/7/comments": [[{"created_at": "2", "user": user, "body": "hi"}]],
            "repos/a/b/compare/rel%2F1..." + SHA: {"behind_by": 0},
            f"repos/a/b/commits/{SHA}/check-runs": [{"total_count": 0, "check_runs": []}],
            f"repos/a/b/commits/{SHA}/status": [{"total_count": 0, "statuses": []}],
            "graphql": [self.threads(True), self.threads(False)],
            "repos/a/b/pulls/7/merge": {"merged": True, "sha": "c" * 40}, **change}
        self.calls = []

    @staticmethod
    def threads(*resolved):
        nodes = [{"isResolved": r} for r in resolved]
        return {"data": {"repository": {"pullRequest": {"reviewThreads": {"nodes": nodes}}}}}

    def __call__(self, cmd, **_):
        self.calls.append(cmd)
        path = next(w for w in cmd if w == "graphql" or w.startswith("repos/")).split("?")[0]
        answer = self.answers[path]
        if isinstance(answer, str):
            return subprocess.CompletedProcess(cmd, 1, "", answer)
        return subprocess.CompletedProcess(cmd, 0, json.dumps(answer), "")


class GitHubAdapter(unittest.TestCase):
    CHECKS, STATUS = f"repos/a/b/commits/{SHA}/check-runs", f"repos/a/b/commits/{SHA}/status"

    def read(self, **change):
        with mock.patch.object(m.subprocess, "run", FakeGh(**change)):
            return m.GitHub().read("a/b", 7)

    def test_reads_every_page_and_a_renamed_files_old_path(self):
        pr = self.read()
        self.assertEqual(pr.files, ["a", "new", "old"])
        self.assertEqual(pr.unresolved_threads, 1)
        self.assertTrue(pr.contains_base_tip)

    def test_incomplete_lists_are_unreadable(self):
        for change in ({"repos/a/b/pulls/7/files": [[{"filename": "a"}]]},
                       {self.CHECKS: [{"total_count": 1, "check_runs": []}]}):
            with self.assertRaises(m.Unreadable):
                self.read(**change)

    def test_failed_call_is_unreadable(self):
        with self.assertRaisesRegex(m.Unreadable, "HTTP 502"):
            self.read(graphql="HTTP 502")

    def checks(self, runs, statuses=()):
        runs = [{"id": i, "name": n, "status": s, "conclusion": c} for i, n, s, c in runs]
        statuses = [{"context": n, "state": s} for n, s in statuses]
        return self.read(**{self.CHECKS: [{"total_count": len(runs), "check_runs": runs}],
                            self.STATUS: [{"total_count": len(statuses), "statuses": statuses}]}).checks

    def test_newest_run_of_a_check_wins(self):
        done = "completed"
        self.assertEqual(self.checks([(2, "t", done, "success"), (1, "t", done, "cancelled")]), {"t": "success"})
        self.assertEqual(self.checks([(2, "t", "queued", None), (1, "t", done, "success")]), {"t": "pending"})

    def test_unknown_results_count_as_failed(self):
        self.assertEqual(self.checks([(1, "t", "completed", "stale")], [("s", "error")]), {"t": "failed", "s": "failed"})

    def test_a_status_cannot_turn_a_check_run_green(self):
        self.assertEqual(self.checks([(1, "t", "completed", "failure")], [("t", "success")]), {"t": "failed"})
        self.assertEqual(self.checks([(1, "t", "in_progress", None)], [("t", "success")]), {"t": "pending"})
        self.assertEqual(self.checks([(1, "t", "completed", "success")], [("t", "failure")]), {"t": "failed"})

    def test_reviews_and_comments_are_ordered_by_time(self):
        review = {"submitted_at": "1", "user": {"login": BOT}, "body": None, "commit_id": OLD, "state": "COMMENTED"}
        self.assertEqual(self.read(**{"repos/a/b/pulls/7/reviews": [[review]]}).statements,
                         [(BOT, "", OLD), (BOT, "hi", None)])

    def test_request_for_changes_stands_until_approved_or_dismissed(self):
        def after(*states):
            reviews = [{"submitted_at": str(i), "user": {"login": "ann"}, "body": "", "commit_id": SHA, "state": s}
                       for i, s in enumerate(states)]
            return self.read(**{"repos/a/b/pulls/7/reviews": [reviews]}).changes_requested
        self.assertEqual(after("CHANGES_REQUESTED", "COMMENTED"), ["ann"])
        self.assertEqual(after("CHANGES_REQUESTED", "APPROVED"), [])
        self.assertEqual(after("CHANGES_REQUESTED", "DISMISSED"), [])

    def merge(self, answer):
        gh = FakeGh(**{"repos/a/b/pulls/7/merge": answer})
        with mock.patch.object(m.subprocess, "run", gh):
            return m.GitHub().merge("a/b", 7, SHA, "feat: `x` (#7)", "@body $(x)"), gh.calls[0]

    def test_merge_is_a_squash_pinned_to_the_commit(self):
        merged, call = self.merge({"merged": True, "sha": "c" * 40})
        self.assertEqual(merged, "c" * 40)
        for word in ("PUT", f"sha={SHA}", "merge_method=squash", "commit_title=feat: `x` (#7)", "commit_message=@body $(x)"):
            self.assertIn(word, call)
        self.assertNotIn("-F", call)   # -F would read a file for a message that starts with @

    def test_unconfirmed_merge_is_not_a_merge(self):
        for answer in ({"merged": False, "message": "no"}, {}, "HTTP 409"):
            with self.assertRaises(m.Unreadable):
                self.merge(answer)


if __name__ == "__main__":
    unittest.main()
