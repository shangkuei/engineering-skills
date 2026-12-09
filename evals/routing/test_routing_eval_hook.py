"""Unit tests for the push gate in scripts/routing_eval_hook.py."""
import os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
import routing_eval_hook as hook

class Classify(unittest.TestCase):
    def test_plain_and_option_pushes_are_gated(self):
        # Global options with a separate value must not hide the push from the gate.
        for cmd in ["git push", "git push -u origin main", "git -C /repo push", "git -c push.default=current push",
                    "cd /repo && git push", "GIT_TRACE=1 git push", "git --git-dir .git push origin x"]:
            self.assertEqual(hook.classify(cmd), "push", cmd)

    def test_other_commands_pass(self):
        for cmd in ["ls -la", "git status", "echo git push", "git log --grep push", "git commit -m 'push it'"]:
            self.assertIsNone(hook.classify(cmd), cmd)

    def test_push_with_another_git_command_is_rejected(self):
        # The hook runs before the whole call, so a commit in the same call would push an unchecked HEAD.
        for cmd in ['git commit -m "feat: x" && git push', "git add -A; git commit -m x; git push",
                    "git commit -m x\ngit push", "git rebase main || true && git push"]:
            self.assertEqual(hook.classify(cmd), "mixed", cmd)

    def test_multiline_message_is_one_command(self):
        self.assertIsNone(hook.classify('git commit -m "line one\ngit push later"'))

if __name__ == "__main__":
    unittest.main()
