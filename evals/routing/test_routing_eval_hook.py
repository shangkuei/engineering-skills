"""Unit tests for the pre-push hook and the Claude Code guard around it."""
import importlib.machinery, importlib.util, os, sys, unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import routing_eval_hook as guard

def load_pre_push():
    path = os.path.join(ROOT, ".githooks", "pre-push")
    loader = importlib.machinery.SourceFileLoader("pre_push", path)
    spec = importlib.util.spec_from_loader("pre_push", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module

pre_push = load_pre_push()
A, B, Z = "a" * 40, "b" * 40, "0" * 40

class PushedCommits(unittest.TestCase):
    def test_every_pushed_ref_is_checked_once(self):
        # Git resolves --repo, --tags, refspecs and the rest; the hook only reads what git hands it.
        lines = [f"refs/heads/feature {A} refs/heads/feature {Z}",
                 f"refs/tags/v1 {B} refs/tags/v1 {Z}",
                 f"refs/heads/other {A} refs/heads/other {Z}"]
        self.assertEqual(pre_push.pushed_commits(lines), [A, B])

    def test_deletions_send_nothing(self):
        self.assertEqual(pre_push.pushed_commits([f"(delete) {Z} refs/heads/old {A}"]), [])

class Guard(unittest.TestCase):
    def test_non_push_commands_pass(self):
        for cmd in ["ls", "git status", "git config core.hooksPath .githooks"]:
            self.assertIsNone(guard.check(cmd, ""), cmd)

    def test_push_needs_the_hook_enabled(self):
        self.assertIsNone(guard.check("git push origin feature", ".githooks"))
        # A hooksPath someone set on purpose is theirs to change, so the guard blocks instead of overriding it.
        self.assertIn("will not run", guard.check("git push", "/custom/hooks"))

    def test_bypasses_are_blocked(self):
        # Without these, an agent could publish a trigger change the pre-push hook never saw.
        # Git option names and config keys are case- and prefix-flexible, so each class of bypass is matched whole.
        for cmd in ["git push --no-verify", "git -c core.hooksPath=/dev/null push", "(git push --no-verify origin x)",
                    "git -c core.hookspath=/dev/null push", "git -c CORE.HOOKSPATH=x PUSH", "git push --no-verif",
                    "GIT_CONFIG_PARAMETERS=\"'core.hookspath'='/x'\" git push",
                    "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.hooksPath GIT_CONFIG_VALUE_0=/x git push",
                    "git --config-env=core.hooksPath=H push"]:
            self.assertIn("Do not skip", guard.check(cmd, ".githooks"), cmd)

if __name__ == "__main__":
    unittest.main()
