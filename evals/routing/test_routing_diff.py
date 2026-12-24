"""Unit tests for the deterministic parts of the routing diff. Run: python3 -m unittest discover -s evals/routing -v"""
import os, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import route_eval, routing_diff

SKILL = "---\nname: {n}\ndescription: {d}\n{extra}---\n\nBody text.\n"

def skill(name, desc, extra=""):
    return routing_diff.frontmatter(SKILL.format(n=name, d=desc, extra=extra))

class Frontmatter(unittest.TestCase):
    def test_body_edits_do_not_count_as_trigger_changes(self):
        # Only the frontmatter decides routing, so a body-only edit must not trigger a paid eval.
        a = routing_diff.frontmatter("---\nname: x\ndescription: d\n---\nold body\n")
        b = routing_diff.frontmatter("---\nname: x\ndescription: d\n---\nnew body\n")
        self.assertEqual(a, b)

    def test_missing_frontmatter_is_empty(self):
        self.assertEqual(routing_diff.frontmatter("# no frontmatter\n"), "")

class ChangedSkills(unittest.TestCase):
    def changed(self, base, head):
        with mock.patch.object(routing_diff, "skill_frontmatters", side_effect=[base, head]):
            return routing_diff.changed_skills("b", "h")

    def test_description_edit_is_routable(self):
        self.assertEqual(self.changed({"a": skill("a", "old")}, {"a": skill("a", "new")}), {"a": True})

    def test_added_skill_is_routable_and_removed_is_not(self):
        got = self.changed({"gone": skill("gone", "d")}, {"new": skill("new", "d")})
        self.assertEqual(got, {"gone": False, "new": True})

    def test_entry_skill_is_not_routable(self):
        # Entry skills run only by name, so their descriptions never compete for routing.
        head = {"launch": skill("launch", "new", "disable-model-invocation: true\n")}
        self.assertEqual(self.changed({"launch": skill("launch", "old", "disable-model-invocation: true\n")}, head),
                         {"launch": False})

    def test_unchanged_skills_are_ignored(self):
        same = {"a": skill("a", "d")}
        self.assertEqual(self.changed(same, dict(same)), {})

class Selection(unittest.TestCase):
    def test_only_sets_that_expect_a_changed_skill_run(self):
        sets = {"trio.json": [{"expect": "idea-refine"}, {"expect": "other"}],
                "audit.json": [{"expect": "code-review-and-quality"}]}
        self.assertEqual(list(routing_diff.select_sets(sets, {"idea-refine"})), ["trio.json"])

    def test_not_cases_select_a_set_but_do_not_cover_the_skill(self):
        sets = {"neg.json": [{"expect": "not:constraint-driven-development"}, {"expect": "other"}]}
        self.assertEqual(list(routing_diff.select_sets(sets, {"constraint-driven-development"})), ["neg.json"])

    def test_compare_reports_only_moved_rows(self):
        base = [{"query": "q1", "expect": "a", "got": ["a"], "hits": 1},
                {"query": "q2", "expect": "b", "got": ["b"], "hits": 1}]
        head = [{"query": "q1", "expect": "a", "got": ["a"], "hits": 1},
                {"query": "q2", "expect": "b", "got": ["c"], "hits": 0}]
        self.assertEqual(routing_diff.compare(base, head), [("q2", "b", ["b"], ["c"], -1)])

class Failures(unittest.TestCase):
    def test_errors_and_timeouts_are_failures_not_misses(self):
        # An auth error on both sides scores 0 vs 0; it must fail rather than pass as "no regression".
        outs = [{"query": "q", "got": ["error:Invalid API key", "timeout", "none(tool:Bash)", "a"]}]
        self.assertEqual([g for _, g in routing_diff.failed_runs(outs)], ["error:Invalid API key", "timeout"])

class Hits(unittest.TestCase):
    def test_not_expectation_and_errors(self):
        self.assertTrue(route_eval.is_hit("not:a", "b", set()))
        self.assertFalse(route_eval.is_hit("not:a", "a", set()))
        self.assertFalse(route_eval.is_hit("a", "error:Invalid API key", set()))

    def test_other_fails_only_when_a_competing_skill_is_picked(self):
        competitors = {"idea-refine", "interview-me"}
        self.assertTrue(route_eval.is_hit("other", "code-review-and-quality", competitors))
        self.assertFalse(route_eval.is_hit("other", "interview-me", competitors))

if __name__ == "__main__":
    unittest.main()
