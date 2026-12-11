"""Unit tests for the git hooks in .githooks/ and the agent guard in scripts/agent_guard.py."""
import importlib.machinery, importlib.util, json, os, subprocess, sys, tempfile, unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import agent_guard as guard

def load_hook(name):
    path = os.path.join(ROOT, ".githooks", name)
    loader = importlib.machinery.SourceFileLoader(name.replace("-", "_"), path)
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module

pre_push, commit_msg, pre_commit = load_hook("pre-push"), load_hook("commit-msg"), load_hook("pre-commit")
A, B, Z = "a" * 40, "b" * 40, "0" * 40

def blocked(command):
    """The first rule error for a shell command, ignoring whether git hooks are enabled in this clone."""
    return next((e for e in (rule(command) for rule in guard.RULES) if e), None)

class PrePush(unittest.TestCase):
    def test_every_pushed_ref_is_checked_once(self):
        # Git resolves --repo, --tags, refspecs and the rest; the hook only reads what git hands it.
        lines = [f"refs/heads/feature {A} refs/heads/feature {Z}",
                 f"refs/tags/v1 {B} refs/tags/v1 {Z}",
                 f"refs/heads/other {A} refs/heads/other {Z}"]
        self.assertEqual(pre_push.pushed_commits(lines), [A, B])

    def test_deletions_send_nothing(self):
        self.assertEqual(pre_push.pushed_commits([f"(delete) {Z} refs/heads/old {A}"]), [])

    def test_human_only_paths(self):
        changed = ["skills/x/SKILL.md", "AGENTS.md", "AGENTS.md.bak", ".githooks/pre-push", "docs/licenses/a.txt",
                   "docs/upstreams.md", ".agents/hooks.json"]
        self.assertEqual(pre_push.human_only(changed),
                         ["AGENTS.md", ".githooks/pre-push", "docs/licenses/a.txt", ".agents/hooks.json"])

    def test_repo_git_variables_are_dropped_for_the_tests(self):
        # From a linked worktree git hands the hook GIT_DIR; the tests' own repos must not inherit it.
        saved = {k: os.environ.get(k) for k in ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE")}
        os.environ.update(GIT_DIR="/x/.git", GIT_INDEX_FILE="/x/index", GIT_WORK_TREE="/x")
        try:
            env = pre_push.without_repo_env(ROOT)
        finally:
            for k, v in saved.items():
                os.environ.pop(k) if v is None else os.environ.__setitem__(k, v)
        self.assertFalse({"GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE"} & set(env))
        self.assertIn("PATH", env)

class CommitMsg(unittest.TestCase):
    def test_conventional_subjects_pass(self):
        for msg in ["feat: add x", "fix(hooks): y", "docs!: z", "\n# comment\nchore: w\n\nbody",
                    "Merge branch 'main'", "fixup! feat: add x", 'Revert "feat: add x"']:
            self.assertIsNone(commit_msg.check(msg), msg)

    def test_stored_messages_keep_a_leading_hash_line(self):
        # Git keeps a leading # line from `-m`, so on a finished commit that line is the subject.
        msg = "# Not a conventional subject\n\nfeat: this is the body"
        self.assertIn("conventional commit", commit_msg.check(msg, stored=True))
        self.assertIsNone(commit_msg.check("feat: x\n\n# kept in the body", stored=True))

    def test_pr_titles_get_no_commit_exemptions(self):
        # The title becomes the squash commit on main, so "Merge ..." or "fixup! ..." must not pass there.
        for title in ["Merge branch 'x'", "fixup! feat: x", "WIP stuff"]:
            self.assertIn("conventional commit", commit_msg.check(title, title=True), title)
        self.assertIsNone(commit_msg.check('Revert "feat: x"', title=True))
        self.assertIsNone(commit_msg.check("feat: x", title=True))

    def test_other_subjects_fail_and_name_the_fix(self):
        for msg in ["updated stuff", "Feat: x", "feat:x", "feature: x", "", "# only a comment"]:
            self.assertIn("conventional commit", commit_msg.check(msg), msg)

class PreCommit(unittest.TestCase):
    def test_only_shared_references_trigger_the_check(self):
        self.assertTrue(pre_commit.touches_shared(["skills/a/references/shared/x.md"]))
        self.assertFalse(pre_commit.touches_shared(["skills/a/references/x.md", "README.md"]))

    def test_checks_the_staged_files_not_the_working_tree(self):
        # Both copies edited alike, but only one staged: the commit would carry drifted copies.
        with tempfile.TemporaryDirectory() as repo:
            git = lambda *a: subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t",
                                             "-c", "commit.gpgsign=false", *a], cwd=repo, check=True, capture_output=True)
            git("init", "-q")
            os.makedirs(os.path.join(repo, "scripts"))
            with open(os.path.join(ROOT, "scripts", "check-shared-refs.sh")) as src, \
                 open(os.path.join(repo, "scripts", "check-shared-refs.sh"), "w") as dst:
                dst.write(src.read())
            def write_copies(text):
                for skill in ("a", "b"):
                    folder = os.path.join(repo, "skills", skill, "references", "shared")
                    os.makedirs(folder, exist_ok=True)
                    with open(os.path.join(folder, "x.md"), "w") as f:
                        f.write(text)
            write_copies("v1\n")
            git("add", "-A")
            git("commit", "-q", "-m", "init")
            write_copies("v2\n")
            git("add", "skills/a/references/shared/x.md")
            hook = os.path.join(ROOT, ".githooks", "pre-commit")
            self.assertEqual(subprocess.run([sys.executable, hook], cwd=repo, capture_output=True).returncode, 1)
            git("add", "skills/b/references/shared/x.md")
            self.assertEqual(subprocess.run([sys.executable, hook], cwd=repo, capture_output=True).returncode, 0)

class HookBypass(unittest.TestCase):
    def test_bypasses_are_blocked(self):
        # Without these, an agent could publish a change the git hooks never saw. Git option names and
        # config keys are case- and prefix-flexible, so each class of bypass is matched whole.
        for cmd in ["git push --no-verify", "git push --no-veri origin x", "git commit -n -m x", "git commit -nm x",
                    "git commit -nmfix", "git -c core.hooksPath=/dev/null push", "git -c CORE.HOOKSPATH=x PUSH",
                    "(git push --no-verify origin x)", "git push --no-verif", "git --config-env=core.hooksPath=H push",
                    "GIT_CONFIG_PARAMETERS=\"'core.hookspath'='/x'\" git push",
                    "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.hooksPath GIT_CONFIG_VALUE_0=/x git push",
                    "export GIT_CONFIG_GLOBAL=/x; git commit -m x",
                    "cat <<EOF > x\nhi\nEOF\ngit commit --no-verify -m x", "git add .\ngit commit -n -m x",
                    "git add x\ngit push --no-verify\ncat <<EOF > f\nb\nEOF",
                    "env GIT_CONFIG_GLOBAL=/x git push", "sudo git push --no-verify",
                    "git push \\\n--no-verify origin x", "git commit -u --no-verify -m x",
                    "git commit -S --no-verify -m x", "git commit --untracked-files --no-verify -m x",
                    "echo a\\\\\ngit push --no-verify", "cat <<'EOF'\nx\\\nEOF\ngit push --no-verify\nEOF",
                    "git add x # stage\ngit push --no-verify", "git status\n# then push\ngit push --no-verify",
                    "git push origin a#b --no-verify", "git commit --no-verif -m x",
                    "git --git-dir /r/.git --work-tree /r commit --no-verify -m x",
                    "git --namespace n --git-dir=/r/.git push --no-verify", "git --shallow-file x commit --no-verify -m x", "git -c include.path=/x.cfg commit -m x",
                    "git -c includeIf.gitdir:/r/.path=/x.cfg push",
                    "if git push --no-verify origin x; then echo ok; fi", "while git commit -n -m x; do :; done",
                    "! git push --no-verify", "{ git push --no-verify; }", "if GIT_CONFIG_GLOBAL=/x git push; then :; fi",
                    "git config --replace-all core.hooksPath /dev/null && git commit -m x",
                    "git config core.hooksPath /x", "git config --unset core.hooksPath", "git config unset core.hooksPath",
                    "git config --global core.hooksPath /x", "git config set core.hooksPath /x",
                    "git config include.path /x.cfg", "git config -f .git/config core.hooksPath /x", "git config --remove-section core", "git config --renam foo core", "git config --typ path core.hooksPath /b",
                    "git config --fil .git/config core.hooksPath /a", "git config --remov core",
                    "git config set --value v core.hooksPath /x", "git -C /r config core.hooksPath /x", "git commit --all --no-verify"]:
            self.assertIn("Don't", blocked(cmd) or "", cmd)

    def test_ordinary_commands_pass(self):
        # A guard that fires on legitimate work teaches everyone to bypass it.
        for cmd in ["ls -n", "git status", "git config --get core.hooksPath", "git config core.hooksPath .githooks",
                    'git commit -m "docs: explain core.hooksPath setup"', 'git commit -m "fix: catch --no-verify"',
                    "git commit --message=--no-verify", "git commit -m x && ls -n", 'git commit -am "-n in message"',
                    "git commit -uno -m x", "git commit --no-verbose -m x", "git commit --amend --no-edit",
                    "git push -n origin x", "git push origin fix/git_config-parse", "git push -u origin docs/hookspath",
                    "git commit scripts/git_config.py -m x", "git commit -F - <<'EOF'\nmentions --no-verify\nEOF",
                    'git commit -m "line1\n--no-verify in body"', 'echo "unterminated', "echo git push --no-verify",
                    "GIT_CONFIG_NOSYSTEM=1 git status", "git commit -Skey -m x", "git commit -t -n -m x",
                    "git commit \\\n-m x", 'git commit -m "#12: x" # --no-verify', "git push origin a#b", "git --git-dir /r/.git status",
                    "git commit -- --no-verify", "git config --get core.hooksPath", "git config core.hooksPath",
                    "git config --local core.hooksPath .githooks", "git config --unset user.name", "git config --unset core.editor", "git config --unset-all score.value", "git config --get core.hooksPath x",
                    "git config --get-regexp core.hooksPath x", "git config --default x --get core.hooksPath",
                    "if git push origin x; then echo ok; fi", "git config user.email a@b", "git commit -m x --end-of-options --no-verify",
                    "git --git-dir /w/hookspath/.git commit -m x", "git -C /work/hookspath-demo commit -m x", "git commit --amend --no-edit --no-verbose",
                    "git commit -m 'it'\''s # not --no-verify'"]:
            self.assertIsNone(blocked(cmd), cmd)

class ForcePush(unittest.TestCase):
    def test_force_needs_an_explicit_lease(self):
        for cmd in ["git push -f", "git push --force origin x", "git push -fu origin x", "git push origin +x",
                    "git push --force-with-lease", "git push --force-with-lease=x", "git push \\\n  -f origin x", "git push --force-w origin x", "git push --mirror origin", "git push --mir origin", "git push --force-wi=x origin x",
                    "git --git-dir /r/.git push -f",
                    "git add x\ngit push --force origin x\ngh pr create --body \"$(cat <<'EOF'\nbody\nEOF\n)\""]:
            self.assertIn("--force-with-lease=<branch>:<old-head>", blocked(cmd) or "", cmd)

    def test_lease_with_old_head_passes(self):
        for cmd in [f"git push --force-with-lease=x:{A} origin x", "git push -u origin x",
                    f"git push --force-w=x:{A} origin x", "git push --force-if-includes origin x",
                    'git commit -m "docs: never git push --force"']:
            self.assertIsNone(blocked(cmd), cmd)

class PinnedMerge(unittest.TestCase):
    URL = "repos/shangkuei/engineering-skills/pulls/12/merge"

    def test_unpinned_merges_are_blocked(self):
        for cmd in ["gh pr merge 12 --squash", "env gh pr merge 3", "GH_REPO=a/b gh pr merge 3",
                    f"GH_REPO=a/b gh api -X PUT {self.URL}", f"gh api -X PUT {self.URL}", f"gh api -X PUT {self.URL} -f sha=",
                    f"gh api --method=PUT {self.URL}", f"gh api -XPUT {self.URL} -f merge_method=squash",
                    f"gh api -X PUT {self.URL} -f sha={A}", f"gh api -X PUT {self.URL} -f merge_method=squash",
                    f"gh api -X PUT {self.URL} -f sha={A} -f merge_method=merge"]:
            self.assertIn("AGENTS.md, Merging", blocked(cmd) or "", cmd)

    def test_pinned_squash_merge_passes(self):
        for cmd in [f"gh api -X PUT {self.URL} -f sha={A} -f merge_method=squash",
                    f"gh api -X PUT {self.URL} --field=sha={A} --raw-field=merge_method=squash",
                    f"gh api {self.URL.replace('/merge', '')}", "gh api repos/o/r/pulls/12/merges",
                    f"gh api {self.URL}", f"gh api -X GET {self.URL}"]:
            self.assertIsNone(blocked(cmd), cmd)

class Harnesses(unittest.TestCase):
    def run_guard(self, event, *args):
        return subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "agent_guard.py"), *args],
                              input=event if isinstance(event, str) else json.dumps(event),
                              capture_output=True, text=True)

    def test_claude_and_codex_block_with_exit_2(self):
        res = self.run_guard({"tool_name": "Bash", "tool_input": {"command": "git push --no-verify"}})
        self.assertEqual(res.returncode, 2)
        self.assertIn("Don't skip", res.stderr)

    def test_antigravity_blocks_with_a_json_decision(self):
        res = self.run_guard({"toolCall": {"args": {"CommandLine": "git push --no-verify"}}},
                             "--harness", "antigravity")
        self.assertEqual(res.returncode, 0)
        self.assertEqual(json.loads(res.stdout)["decision"], "deny")
        res = self.run_guard({"toolCall": {"args": {"CommandLine": "ls"}}}, "--harness", "antigravity")
        self.assertEqual(json.loads(res.stdout), {"decision": "allow"})

    def test_bad_input_fails_closed(self):
        for bad in ["not json", "[1]"]:
            self.assertEqual(self.run_guard(bad).returncode, 2, bad)
        self.assertEqual(json.loads(self.run_guard("not json", "--harness", "antigravity").stdout)["decision"], "deny")

    def test_other_tools_pass(self):
        self.assertEqual(self.run_guard({"tool_name": "Edit", "tool_input": {"file_path": "x"}}).returncode, 0)

    def test_git_hooks_must_be_on(self):
        with tempfile.TemporaryDirectory() as repo:
            subprocess.run(["git", "init", "-q", repo], check=True)
            event = {"tool_name": "Bash", "tool_input": {"command": "git push"}, "cwd": repo}
            res = self.run_guard(event)
            self.assertEqual(res.returncode, 2)
            self.assertIn("git config core.hooksPath .githooks", res.stderr)
            subprocess.run(["git", "config", "core.hooksPath", "/custom"], cwd=repo, check=True)
            self.assertIn("Ask the user", self.run_guard(event).stderr)
            subprocess.run(["git", "config", "core.hooksPath", ".githooks"], cwd=repo, check=True)
            self.assertEqual(self.run_guard(event).returncode, 0)

if __name__ == "__main__":
    unittest.main()
