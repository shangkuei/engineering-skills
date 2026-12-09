"""Unit tests for the push gate in scripts/routing_eval_hook.py."""
import os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
import routing_eval_hook as hook

def kind(cmd):
    found = hook.classify(cmd)
    return found and found[0]

class Classify(unittest.TestCase):
    def test_plain_option_and_grouped_pushes_are_gated(self):
        # Global options with a separate value, and shell grouping, must not hide the push from the gate.
        for cmd in ["git push", "git push -u origin main", "git -C /repo push", "git -c push.default=current push",
                    "cd /repo && git push", "GIT_TRACE=1 git push", "git --git-dir .git push origin x",
                    "(git push)", "{ git push; }", "( cd /repo && git push origin main )"]:
            self.assertEqual(kind(cmd), "push", cmd)

    def test_other_commands_pass(self):
        for cmd in ["ls -la", "git status", "echo git push", "git log --grep push", "git commit -m 'push (it)'"]:
            self.assertIsNone(kind(cmd), cmd)

    def test_push_with_another_git_command_is_rejected(self):
        # The hook runs before the whole call, so a commit in the same call would push an unchecked commit.
        for cmd in ['git commit -m "feat: x" && git push', "git add -A; git commit -m x; git push",
                    "git commit -m x\ngit push", "git rebase main || true && git push",
                    "(git commit -m x && git push)"]:
            self.assertEqual(kind(cmd), "mixed", cmd)

    def test_multiline_message_is_one_command(self):
        self.assertIsNone(kind('git commit -m "line one\ngit push later"'))

class PushSources(unittest.TestCase):
    def sources(self, cmd):
        return hook.push_sources(hook.classify(cmd)[1])

    def test_no_refspec_pushes_head(self):
        self.assertEqual(self.sources("git push -u origin"), ["HEAD"])

    def test_named_branch_is_checked_instead_of_head(self):
        # Pushing another branch must evaluate that branch, not whatever is checked out.
        self.assertEqual(self.sources("git push origin feature"), ["feature"])
        self.assertEqual(self.sources("git push -o ci.skip origin +feature:main other"), ["feature", "other"])

    def test_delete_sends_nothing_and_all_is_refused(self):
        self.assertEqual(self.sources("git push origin :old"), [])
        self.assertIsNone(self.sources("git push --all origin"))
        # Tags can point at commits on other branches, so --tags cannot be checked through HEAD.
        self.assertIsNone(self.sources("git push --tags origin"))

if __name__ == "__main__":
    unittest.main()
