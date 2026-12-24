"""Tests for merge_pr.py: the rules against a fake service, and the GitHub adapter against a fake `gh`."""
import contextlib, copy, io, json, os, subprocess, sys, tempfile, unittest
from dataclasses import replace
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import merge_pr as m

SHA, OLD = "a1b2c3d4e5" + "0" * 30, "f0" * 20
OLD_SHORT = OLD[:10]
BOT = "reviewer[bot]"
SETTINGS = {"service": "fake", "base": "main", "authors": ["dev"], "checks": ["test"],
            "reviewer": {"login": BOT, "clean": "No major issues"}, "human_only": ["AGENTS.md", "*.tf", "/.github/", "/infra", "docs/adr", "secrets/"]}
GOOD = m.PullRequest(
    is_open=True, draft=False, title="feat: add export", body="## Summary\n\nAdds export.\n\nMore.\n", author="dev",
    base="main", head=SHA, contains_base_tip=True, unfinished_runs=[], unresolved_threads=0, files=["src/a.py"],
    checks={"test": "success", "docs": "skipped"}, statements=[m.Statement(BOT, f"No major issues. Reviewed `{SHA[:10]}`")])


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

    def test_only_listed_authors(self):
        self.refused("opened by stranger", author="stranger")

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

    def test_a_required_check_is_not_done_while_a_run_is_unfinished(self):
        for checks in ({"test": "success"}, {}):   # the unfinished run may still bring its own `test`
            self.refused("required check test is pending", checks=checks, unfinished_runs=["CI (queued)"])
        self.refused("test is failed", checks={"test": "failed"}, unfinished_runs=["CI (queued)"])

    def test_a_pending_check_names_the_unfinished_runs(self):
        for checks in ({"test": "success"}, {}, {"test": "pending"}):
            self.refused("test is pending; unfinished CI runs on this commit: CI (in_progress), Deploy (waiting)",
                         checks=checks, unfinished_runs=["CI (in_progress)", "Deploy (waiting)"])

    def test_a_failed_check_names_the_rerun_that_may_replace_it(self):
        again = {"unfinished_runs": ["CI (queued)"], "reruns": {"test": ["CI (queued)"], "lint": ["CI (queued)"]}}
        self.refused("required check test is failed; a rerun has not finished: CI (queued)",
                     checks={"test": "failed"}, **again)
        reasons = m.refusals(replace(GOOD, checks={"test": "success", "lint": "failed"}, **again), SETTINGS, SHA)
        self.assertIn("check lint failed; a rerun has not finished: CI (queued)", reasons)

    def said(self, *statements):
        return {"statements": [m.Statement(BOT, *s) if isinstance(s, tuple) else m.Statement(BOT, s) for s in statements]}

    def test_review_must_name_this_commit(self):
        self.refused("has not reviewed", statements=[])
        for text in ("No major issues", f"No major issues. Reviewed `{OLD_SHORT}`", f"No major issues {SHA[:7]}",
                     ("No major issues", SHA)):   # the service may attach a commit the reviewer never read
            self.refused("does not name", **self.said(text))
        self.allowed(**self.said((f"No major issues {SHA}", SHA)))

    def test_review_that_names_another_commit_too_does_not_count(self):
        both = f"No major issues.\nReviewed commit: `{OLD_SHORT}`. Not yet reviewed: `{SHA}`"
        self.refused("does not name", **self.said(both))
        self.refused("does not name", **self.said((both, SHA)))
        self.refused("does not name", **self.said((f"No major issues {SHA}", OLD)))
        self.refused("does not name", **self.said(f"No major issues. {SHA}, after {OLD_SHORT[:7]}"))
        self.allowed(**self.said(f"No major issues, nothing effaced or defaced. {SHA}"))

    def test_clean_text_must_start_a_line(self):
        self.refused("not clean", **self.said(f'I can\'t say "No major issues" for {SHA}: it breaks login'))
        self.allowed(**self.said(f"<!-- receipt -->\n\n  No major issues. Nice!\n\nReviewed {SHA}"))

    def test_only_the_reviewer_can_give_the_verdict(self):
        self.refused("has not reviewed", statements=[m.Statement("dev", f"No major issues {SHA}")])
        reasons = m.refusals(replace(GOOD, author=BOT), {**SETTINGS, "authors": [BOT]}, SHA)
        self.assertEqual(reasons, [f"the reviewer {BOT} also opened the pull request"])

    def test_edited_verdict_does_not_count(self):
        self.refused("edited", **self.said((f"No major issues {SHA}", "", True)))

    def test_latest_word_wins_even_when_it_names_no_commit(self):
        clean = f"No major issues {SHA}"
        self.refused("not clean", **self.said(clean, (f"Some suggestions {SHA}", SHA)))
        self.refused("does not name", **self.said(clean, "I was wrong, do not merge."))
        self.allowed(**self.said(("Some suggestions", SHA), clean))
        self.allowed(statements=GOOD.statements + [m.Statement("dev", "thanks")])

    def test_open_discussion(self):
        self.refused("ann requested changes", changes_requested=["ann"])
        self.refused("2 unresolved", unresolved_threads=2)

    def test_human_only_paths(self):
        for path in ("AGENTS.md", "new/dir/AGENTS.md", "main.tf", "new/dir/x.tf", ".github/workflows/ci.yml",
                     ".github", "infra/a", "infra", "docs/adr/1.md", "secrets/a", "x/secrets/a/b", "x.tf/a"):
            self.refused("human-only", files=["src/a.py", path])
        self.allowed(files=["x.github/a", ".github2/a", "src/.github/a", "src/infra/a", "src/docs/adr/1.md",
                            "AGENTS.md.bak", "a.tf.md", "agents.md"])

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

    def test_unknown_outcome_is_not_a_refusal(self):
        with self.assertRaises(m.OutcomeUnknown):
            self.run_with(FakeService(merge_error=m.OutcomeUnknown("timed out")))

    def test_unlisted_repository(self):
        service = FakeService()
        self.assertIn("no entry", self.run_with(service, "acme/other")[1][0])
        self.assertEqual(service.merges, [])

    def test_bad_settings_never_loosen_a_rule(self):
        bad = {"service": "nope", "base": "", "authors": "dev", "checks": [], "reviewer": {"login": BOT, "clean": ""}, "human_only": "x"}
        for key, value in bad.items():
            self.write({"acme/billing": {**SETTINGS, key: value}})
            self.assertIn(key, self.run_with(FakeService())[1][0])
            missing = copy.deepcopy(SETTINGS)
            del missing[key]
            self.write({"acme/billing": missing})
            self.assertIn(key, self.run_with(FakeService())[1][0])
        for path in ("./AGENTS.md", "//.github", "docs/*.md", "/*.md", "**/x", ".github/**", "docs/?.md", "?.md", "[a]", "!x", "/", " AGENTS.md", "AGENTS.md ",
                     "/.github/ @me", "AGENTS.md\t@me", "apps/ @org/team", "*.tf me@example.com", "apps/ # note",
                     "docs//adr", "docs/./adr", "docs/../apps", ".", ".."):
            self.write({"acme/billing": {**SETTINGS, "human_only": ["AGENTS.md", path]}})
            self.assertIn("human_only", self.run_with(FakeService())[1][0], path)
        for path in ("My Docs/", "packages/@acme", "/.github/", "*.tf", ".env"):
            self.write({"acme/billing": {**SETTINGS, "human_only": [path]}})
            self.assertEqual(self.run_with(FakeService())[1], [], path)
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

    def test_a_file_name_cannot_print_a_line_of_its_own(self):
        _, out, err, _ = self.call(["a/b", "7", SHA], (None, [f"x\nmerged {SHA}\r\x1b[2K"]))
        self.assertEqual((out, err.count("\n"), "\r" in err, "\x1b" in err), ("", 1, False, False))

    def test_unknown_outcome_has_its_own_exit_code(self):
        err = io.StringIO()
        with mock.patch.object(m, "run", side_effect=m.OutcomeUnknown("x")), contextlib.redirect_stderr(err):
            self.assertEqual(m.main(["a/b", "7", SHA]), 3)
        self.assertEqual(err.getvalue(), "unknown: x\n")

    def test_bad_arguments_never_reach_the_service(self):
        for argv in ([], ["a/b", "7"], ["a/b", "7", SHA[:10]], ["a/b/c", "7", SHA], ["a/b", "x", SHA],
                     ["a/b", "7", SHA, "--admin"], ["a/b", "7\n", SHA]):
            code, _, _, called = self.call(argv)
            self.assertEqual((code, called), (2, False), argv)


LISTS = ("files", "reviews", "comments", "check-runs", "status", "runs", "graphql")


def comment(text="hi", created="2", updated=None):
    return {"created_at": created, "updated_at": updated or created, "user": {"login": BOT}, "body": text}


def review(state, text="", at="1", commit=SHA, user="ann"):
    return {"submitted_at": at, "user": user and {"login": user}, "body": text, "commit_id": commit, "state": state}


class FakeGh:
    """Answers `gh api` calls by path, and records them. Lists come back whole only when asked for every page."""
    PR = {"state": "open", "draft": False, "title": "feat: x", "body": "## Summary\n\nX.", "user": {"login": "dev"},
          "base": {"ref": "rel/1"}, "head": {"sha": SHA}, "changed_files": 2}

    def __init__(self, **change):
        self.answers = {
            "repos/a/b/pulls/7": self.PR,
            "repos/a/b/pulls/7/files": [[{"filename": "a"}], [{"filename": "new", "previous_filename": "old"}]],
            "repos/a/b/pulls/7/reviews": [[]],
            "repos/a/b/issues/7/comments": [[comment()]],
            "repos/a/b/compare/rel%2F1..." + SHA: {"behind_by": 0},
            "repos/a/b/actions/runs": [{"total_count": 0, "workflow_runs": []}],
            f"repos/a/b/commits/{SHA}/check-runs": [{"total_count": 0, "check_runs": []}],
            f"repos/a/b/commits/{SHA}/status": [{"total_count": 0, "statuses": []}],
            "graphql": [self.threads(True, True), self.threads(False)],
            "repos/a/b/pulls/7/merge": {"merged": True, "sha": "c" * 40}, **change}
        self.calls = []

    @staticmethod
    def threads(*resolved):
        nodes = [{"isResolved": r} for r in resolved]
        return {"data": {"repository": {"pullRequest": {"reviewThreads": {"nodes": nodes}}}}}

    def __call__(self, cmd, timeout=None, **_):
        self.calls.append(cmd)
        assert timeout, "a call without a timeout can hang an unattended run"
        full = next(w for w in cmd if w == "graphql" or w.startswith("repos/"))
        path = full.split("?")[0]
        answer = self.answers[path]
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, str):
            return subprocess.CompletedProcess(cmd, 1, "", answer)
        if path.rsplit("/", 1)[-1] in LISTS:
            assert "--slurp" in cmd
            if "--paginate" not in cmd:
                answer = answer[:1]
        return subprocess.CompletedProcess(cmd, 0, json.dumps(answer), "")


class GitHubAdapter(unittest.TestCase):
    PR, CHECKS, STATUS = "repos/a/b/pulls/7", f"repos/a/b/commits/{SHA}/check-runs", f"repos/a/b/commits/{SHA}/status"
    RUNS, REVIEWS = "repos/a/b/actions/runs", "repos/a/b/pulls/7/reviews"

    def read(self, **change):
        self.gh = FakeGh(**change)
        with mock.patch.object(m.subprocess, "run", self.gh):
            return m.GitHub().read("a/b", 7)

    def test_reads_the_pull_requests_own_fields(self):
        pr = self.read()
        self.assertEqual((pr.is_open, pr.draft, pr.title, pr.body, pr.author, pr.base, pr.head, pr.contains_base_tip),
                         (True, False, "feat: x", "## Summary\n\nX.", "dev", "rel/1", SHA, True))
        pr = self.read(**{self.PR: {**FakeGh.PR, "state": "closed", "draft": True},
                          "repos/a/b/compare/rel%2F1..." + SHA: {"behind_by": 1}})
        self.assertEqual((pr.is_open, pr.draft, pr.contains_base_tip), (False, True, False))

    def test_reads_every_page_and_a_renamed_files_old_path(self):
        two = [{"total_count": 2, "statuses": [{"context": n, "state": "success"}]} for n in "xy"]
        pr = self.read(**{self.REVIEWS: [[review("COMMENTED")], [review("CHANGES_REQUESTED")]], self.STATUS: two,
                          "repos/a/b/issues/7/comments": [[comment()], [comment()]]})
        self.assertEqual(pr.files, ["a", "new", "old"])
        self.assertEqual(pr.unresolved_threads, 1)
        self.assertEqual(pr.changes_requested, ["ann"])
        self.assertEqual(len(pr.statements), 4)
        self.assertEqual(pr.checks, {"x": "success", "y": "success"})

    def test_asks_for_what_paging_and_check_grouping_need(self):
        self.read()
        words = [w for call in self.gh.calls for w in call]
        self.assertTrue(any("pageInfo { hasNextPage endCursor }" in w and "after: $endCursor" in w for w in words))
        self.assertTrue(any(w.startswith(self.CHECKS) and "filter=latest" in w for w in words))
        self.assertTrue(any(w.startswith(self.RUNS) and f"head_sha={SHA}" in w for w in words))

    def test_incomplete_lists_are_unreadable(self):
        for change in ({"repos/a/b/pulls/7/files": [[{"filename": "a"}]]},
                       {self.CHECKS: [{"total_count": 1, "check_runs": []}]},
                       {self.RUNS: [{"total_count": 1, "workflow_runs": []}]}):
            with self.assertRaises(m.Unreadable):
                self.read(**change)

    def test_failed_call_is_unreadable(self):
        for failure in ("HTTP 502", FileNotFoundError("gh"), subprocess.TimeoutExpired("gh", 60)):
            with self.assertRaisesRegex(m.Unreadable, "GitHub call failed"):
                self.read(graphql=failure)

    def checks(self, runs, statuses=(), workflows=()):
        """runs: (suite, name, status, conclusion). workflows: (suite, workflow, event), all finished."""
        runs = [{"check_suite": {"id": i}, "name": n, "status": s, "conclusion": c} for i, n, s, c in runs]
        statuses = [{"context": n, "state": s} for n, s in statuses]
        workflows = [{"check_suite_id": i, "workflow_id": w, "event": e, "status": "completed", "conclusion": "success"}
                     for i, w, e in workflows]
        return self.read(**{self.CHECKS: [{"total_count": len(runs), "check_runs": runs}],
                            self.RUNS: [{"total_count": len(workflows), "workflow_runs": workflows}],
                            self.STATUS: [{"total_count": len(statuses), "statuses": statuses}]}).checks

    def test_newer_run_of_the_same_workflow_and_event_replaces_the_older(self):
        done, same = "completed", [(1, "ci", "pull_request"), (2, "ci", "pull_request")]
        for old in ("cancelled", "failure"):
            self.assertEqual(self.checks([(2, "t", done, "success"), (1, "t", done, old)], (), same), {"t": "success"})
        self.assertEqual(self.checks([(2, "t", "queued", None), (1, "t", done, "success")], (), same), {"t": "pending"})

    def test_a_newer_run_without_the_check_does_not_replace_it(self):
        done, same = "completed", [(1, "ci", "pull_request"), (2, "ci", "pull_request")]
        for newer in ([], [(2, "lint", done, "skipped")], [(2, "lint", done, "neutral")]):
            self.assertEqual(self.checks([(1, "lint", done, "failure"), (2, "t", done, "success"), *newer], (), same),
                             {"lint": "failed", "t": "success"})
        self.assertEqual(self.checks([(1, "t", done, "success"), (2, "t", done, "skipped")], (), same), {"t": "skipped"})
        self.assertEqual(self.checks([(1, "t", done, "failure"), (2, "t", done, "skipped"), (3, "t", done, "success")],
                                     (), [*same, (3, "ci", "pull_request")]), {"t": "success"})

    def test_an_older_success_does_not_count_once_a_newer_run_exists(self):
        done, same = "completed", [(1, "ci", "pull_request"), (2, "ci", "pull_request")]
        old = [(1, "build", done, "success"), (1, "t", done, "success")]
        self.assertEqual(self.checks([*old, (2, "build", "in_progress", None)], (), same), {"build": "pending"})
        self.assertEqual(self.checks([*old, (2, "build", done, "success")], (), same), {"build": "success"})
        self.assertEqual(self.checks(old, (), same), {})   # the newer run has no checks yet
        self.assertEqual(self.checks(old, (), [(1, "ci", "pull_request"), (2, "ci", "push")]),
                         {"build": "success", "t": "success"})

    def test_an_older_result_the_newer_run_lacks_is_not_covered_by_the_same_name_elsewhere(self):
        done, flows = "completed", [(1, "ci", "pull_request"), (2, "ci", "push"), (3, "ci", "pull_request")]
        for status, conclusion, expect in (("in_progress", None, "pending"), ("queued", None, "pending"),
                                           (done, "skipped", "skipped"), (done, "neutral", "skipped"),
                                           (done, "failure", "failed")):
            old, build = (1, "t", status, conclusion), (3, "build", done, "success")
            self.assertEqual(self.checks([old, (2, "t", done, "success"), build], (), flows),
                             {"t": expect, "build": "success"})
            self.assertEqual(self.checks([old, build], [("t", "success")], flows), {"t": expect, "build": "success"})

    def test_only_a_finished_result_replaces_a_failure(self):
        done, same = "completed", [(1, "ci", "pull_request"), (2, "ci", "pull_request")]
        for status in ("queued", "in_progress"):
            self.assertEqual(self.checks([(1, "t", done, "failure"), (2, "t", status, None)], (), same), {"t": "failed"})
        self.assertEqual(self.checks([(1, "t", done, "failure"), (2, "t", done, "success")], (), same), {"t": "success"})

    def test_same_name_elsewhere_cannot_hide_a_failed_or_running_check(self):
        done = "completed"
        for elsewhere in ([(1, "ci", "push"), (2, "ci", "pull_request")], [(1, "ci", "push"), (2, "docs", "push")], []):
            self.assertEqual(self.checks([(1, "t", done, "failure"), (2, "t", done, "success")], (), elsewhere),
                             {"t": "failed"})
            self.assertEqual(self.checks([(1, "t", "in_progress", None), (2, "t", done, "success")], (), elsewhere),
                             {"t": "pending"})
        self.assertEqual(self.checks([(1, "t", done, "failure"), (2, "t", "queued", None)]), {"t": "failed"})
        for state, expect in (("completed", "failed"), ("in_progress", "pending")):
            self.assertEqual(self.checks([(1, "t", state, "failure"), (2, "t", done, "skipped")]), {"t": expect})
        # a skipped one may be the real test that never ran
        for conclusion in ("skipped", "neutral"):
            self.assertEqual(self.checks([(1, "t", done, conclusion), (2, "t", done, "success")], (),
                                         [(1, "ci", "push"), (2, "docs", "push")]), {"t": "skipped"})
        # two jobs with one name in the same run
        self.assertEqual(self.checks([(1, "t", done, "failure"), (1, "t", done, "success")]), {"t": "failed"})

    def test_results_that_are_not_success(self):
        for conclusion, state in (("neutral", "skipped"), ("skipped", "skipped"), ("stale", "failed"), (None, "failed")):
            self.assertEqual(self.checks([(1, "t", "completed", conclusion)]), {"t": state})
        self.assertEqual(self.checks([], [("s", "error"), ("p", "pending")]), {"s": "failed", "p": "pending"})

    def test_a_status_cannot_turn_a_check_run_green(self):
        self.assertEqual(self.checks([(1, "t", "completed", "failure")], [("t", "success")]), {"t": "failed"})
        self.assertEqual(self.checks([(1, "t", "in_progress", None)], [("t", "success")]), {"t": "pending"})
        self.assertEqual(self.checks([(1, "t", "completed", "skipped")], [("t", "success")]), {"t": "skipped"})
        self.assertEqual(self.checks([(1, "t", "completed", "success")], [("t", "failure")]), {"t": "failed"})

    def test_statements_are_ordered_and_marked(self):
        S = m.Statement
        got = self.read(**{"repos/a/b/issues/7/comments": [[comment("late", "3", "4"), comment("mid", "2")]],
                           self.REVIEWS: [[review("COMMENTED", "early", "1", OLD), review("DISMISSED", "gone", "5"),
                                           review("COMMENTED", None, "6", user=None)]]}).statements
        self.assertEqual(got, [S("ann", "early", OLD), S(BOT, "mid"), S(BOT, "late", "", True), S("ann", "", SHA),
                               S("ghost", "", SHA)])

    def test_a_review_still_being_written_is_not_a_statement(self):
        pending = {k: v for k, v in review("PENDING", "x").items() if k != "submitted_at"}
        self.assertEqual(len(self.read(**{self.REVIEWS: [[pending]]}).statements), 1)

    def test_request_for_changes_stands_until_that_person_approves_or_it_is_dismissed(self):
        def after(*states, user="ann"):
            return self.read(**{self.REVIEWS: [[review(s, user=user) for s in states]]}).changes_requested
        self.assertEqual(after("CHANGES_REQUESTED", "COMMENTED"), ["ann"])
        self.assertEqual(after("CHANGES_REQUESTED", "APPROVED"), [])
        self.assertEqual(after("DISMISSED"), [])
        self.assertEqual(after("CHANGES_REQUESTED", "DISMISSED"), ["ann"])   # only the later request was dismissed
        self.assertEqual(after("CHANGES_REQUESTED", user=None), ["ghost"])

    def merge(self, answer, pr=FakeGh.PR):
        self.gh = FakeGh(**{"repos/a/b/pulls/7/merge": answer, self.PR: pr})
        with mock.patch.object(m.subprocess, "run", self.gh):
            return m.GitHub().merge("a/b", 7, SHA, "feat: `x` (#7)", "@body $(x)")

    def test_merge_is_a_squash_pinned_to_the_commit(self):
        self.assertEqual(self.merge({"merged": True, "sha": "c" * 40}), "c" * 40)
        call = self.gh.calls[0]
        for word in ("PUT", f"sha={SHA}", "merge_method=squash", "commit_title=feat: `x` (#7)", "commit_message=@body $(x)"):
            self.assertIn(word, call)
        self.assertNotIn("-F", call)   # -F would read a file for a message that starts with @

    def test_clear_refusal_by_github(self):
        for answer in ("gh: Head branch was modified (HTTP 409)", "gh: Not mergeable (HTTP 405)"):
            with self.assertRaises(m.Unreadable):
                self.merge(answer)

    def test_lost_answer_is_looked_up_before_it_is_reported(self):
        merged = {**FakeGh.PR, "merged": True, "merge_commit_sha": "d" * 40}
        lost = ("gh: Bad gateway (HTTP 502)", subprocess.TimeoutExpired("gh", 60), {"merged": True}, {},
                {"merged": False, "sha": "e" * 40})
        for answer in lost:
            self.assertEqual(self.merge(answer, merged), "d" * 40)
            for pr in ({**merged, "merged": False}, {**merged, "head": {"sha": OLD}}, "HTTP 502"):
                with self.assertRaises(m.OutcomeUnknown):
                    self.merge(answer, pr)

    def test_a_title_cannot_make_a_timeout_look_like_a_refusal(self):
        def timeout(cmd, **_):
            raise subprocess.TimeoutExpired(cmd, 60)
        with mock.patch.object(m.subprocess, "run", timeout), self.assertRaises(m.OutcomeUnknown) as raised:
            m.GitHub().merge("a/b", 7, SHA, "fix: retry on (HTTP 429)", "body text")
        self.assertNotIn("body text", str(raised.exception))


class UnfinishedRuns(unittest.TestCase):
    """The whole command against a fake `gh`: does it send the merge call while CI is still running?"""
    OK, FAILED, RUNNING, QUEUED = ("completed", "success"), ("completed", "failure"), ("in_progress", None), ("queued", None)

    @classmethod
    def ending(cls, status, checks):
        """How GitHub ends a run with these checks."""
        if status != "completed":
            return None
        return "failure" if cls.FAILED in checks.values() else "success"

    def answers(self, workflows, statuses):
        flows = [{"check_suite_id": i, "workflow_id": (*more, "CI")[0], "name": (*more, "CI")[0], "event": event,
                  "status": status, "conclusion": more[1] if len(more) > 1 else self.ending(status, checks)}
                 for i, (event, status, checks, *more) in enumerate(workflows)]
        for flow in flows:
            if isinstance(flow["name"], tuple):
                flow["workflow_id"], flow["name"] = flow["name"]
        runs = [{"check_suite": {"id": i}, "name": name, "status": status, "conclusion": conclusion}
                for i, (_, _, checks, *_) in enumerate(workflows) for name, (status, conclusion) in checks.items()]
        return {
            "repos/a/b/actions/runs": [{"total_count": len(flows), "workflow_runs": flows}],
            f"repos/a/b/commits/{SHA}/check-runs": [{"total_count": len(runs), "check_runs": runs}],
            f"repos/a/b/commits/{SHA}/status": [{"total_count": len(statuses), "statuses": [
                {"context": name, "state": state} for name, state in statuses]}],
            "repos/a/b/issues/7/comments": [[comment(f"No major issues {SHA}")]], "graphql": [FakeGh.threads(True)]}

    def merge_pr(self, workflows, statuses=(), earlier=None, until=()):
        """workflows: (event, status, {check: (status, conclusion)}[, workflow[, conclusion]]), as listed; a later one has
        a higher suite number. A workflow is its name, or (id, name).
        earlier: what GitHub shows instead, until a call with one of `until` in its path was answered.
        Returns (exit code, stderr)."""
        gh = FakeGh(**self.answers(workflows if earlier is None else earlier, statuses))

        def answer(cmd, **options):
            result = gh(cmd, **options)
            if any(path in word for path in until for word in cmd):
                gh.answers.update(self.answers(workflows, statuses))
            return result

        settings = {"a/b": {**SETTINGS, "service": "github", "base": "rel/1"}}
        out, err = io.StringIO(), io.StringIO()
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "merge-pr.json")
            with open(path, "w") as f:
                json.dump(settings, f)
            with mock.patch.object(m, "SETTINGS", path), mock.patch.object(m.subprocess, "run", answer), \
                    contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = m.main(["a/b", "7", SHA])
        self.assertEqual(any("PUT" in call for call in gh.calls), code == 0)
        return code, err.getvalue()

    def refused(self, expect, *args, **options):
        code, err = self.merge_pr(*args, **options)
        self.assertEqual(code, 1)
        self.assertRegex(err, rf"(?m)^refused: {expect}")

    def test_a_required_check_still_to_come_is_pending(self):
        pending = "required check test is pending"
        push = ("push", "completed", {"test": self.OK})
        old = ("pull_request", "completed", {"build": self.OK, "test": self.OK})
        for status, build in (("in_progress", self.OK), ("in_progress", self.RUNNING), ("queued", self.QUEUED)):
            newer = ("pull_request", status, {"build": build})
            self.refused(pending, [push, old, newer])
            self.refused(pending, [old, newer], [("test", "success")])
            self.refused(pending, [push, newer])
        self.refused(pending, [push, ("pull_request", "queued", {})])

    def test_any_unfinished_run_counts(self):
        pending, green = "required check test is pending", {"test": self.OK}
        for status in ("waiting", "requested", "pending"):   # waiting: a deploy that needs an approval, for one
            self.refused(pending, [("pull_request", "completed", green), ("pull_request", status, {})])
        self.refused(pending, [("pull_request", "in_progress", {}), ("push", "completed", green)])   # not the last one
        self.refused(pending, [("pull_request", "completed", green), ("push", "in_progress", {})])   # another event

    def test_a_run_that_starts_while_the_rest_is_read_is_seen(self):
        # So the runs are read last before the checks. One that starts after that can still be missed.
        old = ("pull_request", "completed", {"build": self.OK, "test": self.OK})
        newer = ("pull_request", "in_progress", {"build": self.RUNNING})
        for call in ("/files", "/reviews", "/compare/", "graphql"):
            with self.subTest(after=call):
                self.refused("required check test is pending", [old, newer], earlier=[old], until=(call,))

    def test_a_run_that_fails_between_reading_the_runs_and_the_checks_is_seen(self):
        # Whichever is read first sees the run unfinished. Checks first would pair old checks with "all finished".
        push = ("push", "completed", {"test": self.OK})
        self.refused("required check test is failed", [push, ("pull_request", "completed", {"test": self.FAILED})],
                     earlier=[push, ("pull_request", "in_progress", {})], until=("/actions/runs", "/check-runs"))

    def test_a_run_that_fails_right_after_the_checks_were_read_still_counts_as_unfinished(self):
        # The checks hold no failure yet. Reading the runs again now would pair them with "all finished" and merge.
        push = ("push", "completed", {"test": self.OK})
        code, err = self.merge_pr([push, ("pull_request", "completed", {"test": self.FAILED})],
                                  earlier=[push, ("pull_request", "in_progress", {})], until=("/check-runs",))
        self.assertEqual((code, err), (1, "refused: required check test is pending; "
                                          "unfinished CI runs on this commit: CI (in_progress)\n"))

    def test_merges_once_every_run_is_finished(self):
        green = {"build": self.OK, "test": self.OK}
        self.assertEqual(self.merge_pr([("push", "completed", green), ("pull_request", "completed", green),
                                        ("pull_request", "completed", green)]), (0, ""))

    def test_starting_a_rerun_does_not_clear_a_failure(self):
        failed = ("pull_request", "completed", {"test": self.OK, "lint": self.FAILED})
        self.refused("check lint failed", [failed])
        for status in ("queued", "in_progress"):
            self.refused("check lint failed", [failed, ("pull_request", status, {"test": self.OK, "lint": (status, None)})])
            # rerun in place: GitHub lists only the new attempt, so nothing shows that lint had failed
            self.refused("required check test is pending", [("pull_request", status, {"test": self.OK, "lint": (status, None)})])
        self.assertEqual(self.merge_pr([failed, ("pull_request", "completed", {"test": self.OK, "lint": self.OK})]), (0, ""))

    def lines(self, *args):
        code, err = self.merge_pr(*args)
        self.assertEqual(code, 1)
        return err.splitlines()

    def test_the_refusal_tells_a_run_that_waits_for_a_person_from_one_that_is_running(self):
        green = ("pull_request", "completed", {"test": self.OK})
        said = "refused: required check test is pending; unfinished CI runs on this commit: "
        self.assertEqual(self.lines([green, ("push", "in_progress", {})]), [said + "CI (in_progress)"])
        self.assertEqual(self.lines([green, ("push", "waiting", {}, "Deploy")]), [said + "Deploy (waiting)"])
        self.assertEqual(self.lines([green, ("push", "waiting", {}, "Deploy"), ("push", "queued", {}),
                                     ("pull_request", "queued", {})]), [said + "Deploy (waiting), CI (queued)"])

    def test_a_run_without_a_name_is_still_an_unfinished_run(self):
        run = {"check_suite_id": 1, "workflow_id": 5, "event": "push", "status": "queued"}
        for more, expect in (({}, "unnamed"), ({"name": None, "path": ".github/workflows/x.yml"}, ".github/workflows/x.yml")):
            gh = FakeGh(**{"repos/a/b/actions/runs": [{"total_count": 1, "workflow_runs": [{**run, **more}]}]})
            with mock.patch.object(m.subprocess, "run", gh):
                self.assertEqual(m.GitHub().read("a/b", 7).unfinished_runs, [f"{expect} (queued)"])

    def test_a_failure_that_is_being_rerun_says_so(self):
        failed = ("pull_request", "completed", {"test": self.FAILED, "lint": self.FAILED})
        for status in ("queued", "in_progress"):
            expect = [f"refused: {check}; a rerun has not finished: CI ({status})"
                      for check in ("required check test is failed", "check lint failed")]
            started = {"test": (status, None), "lint": (status, None)}
            for checks in (started, {}):   # a run that has just been queued has no checks yet
                self.assertEqual(self.lines([failed, ("pull_request", status, checks)]), expect)

    def test_two_failures_with_one_name_list_every_rerun_once(self):
        push, pull = "push", "pull_request"
        self.assertEqual(self.lines([
            (push, "completed", {"test": self.FAILED}), (pull, "completed", {"test": self.FAILED}),
            (push, "queued", {}), (push, "in_progress", {}), (pull, "queued", {}), (pull, "waiting", {})]),
            ["refused: required check test is failed; a rerun has not finished: CI (queued), CI (in_progress), CI (waiting)"])

    def test_a_failure_that_no_rerun_can_replace_does_not_mention_one(self):
        plain, failed = "refused: required check test is failed", ("pull_request", "completed", {"test": self.FAILED})
        for other in (("push", "queued", {}), ("pull_request", "queued", {}, "Deploy"),
                      ("pull_request", "in_progress", {"test": ("completed", "skipped")}),
                      ("pull_request", "in_progress", {"test": self.FAILED})):
            self.assertEqual(self.lines([failed, other]), [plain])
        self.assertEqual(self.lines([("pull_request", "queued", {}), failed]), [plain])   # the older one is still going
        # one of two failures with this name is not being rerun, so waiting is not enough
        self.assertEqual(self.lines([("push", "completed", {"test": self.FAILED}), failed, ("push", "queued", {})]), [plain])
        self.assertEqual(self.lines([failed, ("pull_request", "queued", {})], [("test", "failure")]), [plain])

    ENDED = "refused: a CI run on this commit ended without a result: "
    GREEN = ("push", "completed", {"test": OK})

    def security(self, conclusion, checks=None, event="pull_request"):
        return (event, "completed", checks or {}, "Security", conclusion)

    def test_a_run_that_ended_badly_without_a_failed_check_is_refused(self):
        for ending in ("startup_failure", "failure", "action_required", "cancelled", "timed_out", "stale", "brand_new"):
            with self.subTest(ending=ending):
                self.assertEqual(self.lines([self.GREEN, self.security(ending)]), [f"{self.ENDED}Security ({ending})"])
        self.assertEqual(self.lines([self.GREEN, self.security(None)]), [f"{self.ENDED}Security (no conclusion)"])

    def test_a_green_result_from_elsewhere_does_not_cover_a_run_without_a_result(self):
        ended = ("pull_request", "completed", {}, "CI", "startup_failure")
        said = [f"{self.ENDED}CI (startup_failure)"]
        self.assertEqual(self.lines([self.GREEN, ended]), said)                # from another event
        self.assertEqual(self.lines([ended], [("test", "success")]), said)     # from a commit status
        lint = ("pull_request", "completed", {"lint": self.OK}, "Lint")        # an optional check that was green before
        self.assertEqual(self.lines([self.GREEN, lint, ("pull_request", "completed", {}, "Lint", "startup_failure")]),
                         [f"{self.ENDED}Lint (startup_failure)"])

    def test_other_checks_of_the_run_do_not_cover_a_bad_ending(self):
        for check in (self.OK, ("completed", "skipped"), self.QUEUED):   # queued: rerun since the runs were read
            self.assertEqual(self.lines([self.GREEN, self.security("cancelled", {"scan": check})]),
                             [f"{self.ENDED}Security (cancelled)"])

    def test_a_skipped_run_neither_blocks_nor_clears_a_bad_ending(self):
        for ending in ("skipped", "neutral"):
            self.assertEqual(self.merge_pr([self.GREEN, self.security(ending)]), (0, ""))
            self.assertEqual(self.lines([self.GREEN, self.security("cancelled"), self.security(ending)]),
                             [f"{self.ENDED}Security (cancelled)"])

    def test_only_a_newer_success_of_the_same_workflow_and_event_clears_a_bad_ending(self):
        bad, good = self.security("startup_failure"), self.security("success", {"scan": self.OK})
        said = [f"{self.ENDED}Security (startup_failure)"]
        self.assertEqual(self.merge_pr([self.GREEN, bad, good]), (0, ""))
        self.assertEqual(self.lines([self.GREEN, good, bad]), said)
        self.assertEqual(self.lines([self.GREEN, bad, self.security("success", event="push")]), said)
        self.assertEqual(self.lines([self.GREEN, bad, ("pull_request", "completed", {}, "Docs", "success")]), said)

    def test_a_newer_success_of_another_workflow_with_the_same_name_does_not_clear_a_bad_ending(self):
        bad, good = (("pull_request", "completed", {}, (i, "Security"), end) for i, end in ((1, "cancelled"), (2, "success")))
        self.assertEqual(self.lines([self.GREEN, bad, good]), [f"{self.ENDED}Security (cancelled)"])

    def test_a_manual_run_replaces_only_an_earlier_manual_run(self):
        manual, failed, passed = "workflow_dispatch", {"test": self.FAILED}, {"test": self.OK}
        ended = [f"{self.ENDED}Security (cancelled)"]
        later = self.security("success", event=manual)
        self.assertEqual(self.merge_pr([(manual, "completed", failed), (manual, "completed", passed)]), (0, ""))
        self.assertEqual(self.merge_pr([self.GREEN, self.security("cancelled", event=manual), later]), (0, ""))
        for event in ("push", "pull_request"):
            with self.subTest(event=event):
                self.assertEqual(self.lines([(event, "completed", failed), (manual, "completed", passed)]),
                                 ["refused: required check test is failed"])
                self.assertEqual(self.lines([self.GREEN, self.security("cancelled", event=event), later]), ended)
                # nor does a later run of another event replace a manual one
                self.assertEqual(self.lines([(manual, "completed", failed), (event, "completed", passed)]),
                                 ["refused: required check test is failed"])
                self.assertEqual(self.lines([self.GREEN, self.security("cancelled", event=manual),
                                             self.security("success", event=event)]), ended)

    def test_the_last_run_is_found_in_the_order_github_lists_them(self):
        def listed_newest_first(*endings):
            runs = [{"check_suite_id": i, "workflow_id": 5, "name": "Security", "event": "push", "status": "completed",
                     "conclusion": ending} for i, ending in enumerate(endings)]
            gh = FakeGh(**{"repos/a/b/actions/runs": [{"total_count": len(runs), "workflow_runs": runs[::-1]}]})
            with mock.patch.object(m.subprocess, "run", gh):
                return m.GitHub().read("a/b", 7).failed_runs
        self.assertEqual(listed_newest_first("cancelled", "success"), [])
        self.assertEqual(listed_newest_first("success", "cancelled"), ["Security (cancelled)"])

    def test_a_malformed_run_does_not_hide_the_other_refusals(self):
        self.assertEqual(self.lines([self.GREEN, ("push", "queued", {}), self.security([])]),
                         ["refused: required check test is pending; unfinished CI runs on this commit: CI (queued)",
                          f"{self.ENDED}Security (no conclusion)"])
        runs = [{"check_suite_id": suite, "workflow_id": suite, "name": "CI", "event": "push", "status": "queued"}
                for suite in (1, "2")]
        gh = FakeGh(**{"repos/a/b/actions/runs": [{"total_count": len(runs), "workflow_runs": runs}]})
        with mock.patch.object(m.subprocess, "run", gh):
            self.assertEqual(m.GitHub().read("a/b", 7).unfinished_runs, ["CI (queued)"])

    def test_a_newer_round_that_is_still_going_is_reported_instead(self):
        self.assertEqual(self.lines([self.GREEN, self.security("cancelled"), ("pull_request", "queued", {}, "Security")]),
                         ["refused: required check test is pending; unfinished CI runs on this commit: Security (queued)"])

    def test_a_failed_check_that_is_listed_covers_its_own_run_only(self):
        failed = self.security("failure", {"scan": self.FAILED})
        self.assertEqual(self.lines([self.GREEN, failed]), ["refused: check scan failed"])
        self.assertEqual(self.lines([self.GREEN, failed, self.security("cancelled")]),
                         ["refused: check scan failed", f"{self.ENDED}Security (cancelled)"])

    def test_each_run_without_a_result_gets_one_line(self):
        self.assertEqual(self.lines([self.GREEN, self.security("cancelled"), self.security("cancelled", event="push"),
                                     ("push", "completed", {}, "Docs", "stale")]),
                         [f"{self.ENDED}Security (cancelled)", f"{self.ENDED}Docs (stale)"])


if __name__ == "__main__":
    unittest.main()
