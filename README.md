# engineering-skills

A pack of engineering workflow skills and specialist agents for coding agents such as Claude Code. Each skill encodes one process a senior engineer follows, from clarifying an idea through spec, plan, build, test, review, and launch.

The pack starts from [Addy Osmani's agent-skills](https://github.com/addyosmani/agent-skills) and adds selected ideas ported from other packs, sharper trigger descriptions, and a routing eval. See [Credits](#credits).

## What's inside

**Entry skills** you invoke by name. They never trigger on their own.

| Skill | What it does |
| --- | --- |
| `spec` | Draft a new specification, or a delta spec for a change to a shipped one. |
| `plan` | Turn an agreed spec into dependency-ordered vertical slices with acceptance criteria. |
| `build` | Build the next pending task, run an approved plan with `auto` or `all`, or draft a PR body with `pr`. |
| `test` | Run test-driven development for new behavior, or the Prove-It workflow for a bug. |
| `review` | Review a change across correctness, readability, architecture, security, and performance. |
| `constraints` | Agree on a project quality bar and enforce it with a check, guard, or ratchet. |
| `launch` | Run launch checks and combine code, security, and test reviews into a go or no-go. |

**Workflow skills** the agent picks up when a task matches their description.

| Phase | Skills |
| --- | --- |
| Clarify | `interview-me`, `idea-refine`, `doubt-driven-development` |
| Define and plan | `spec-driven-development`, `planning-and-task-breakdown`, `api-and-interface-design` |
| Build | `incremental-implementation`, `test-driven-development`, `source-driven-development`, `frontend-ui-engineering`, `context-engineering` |
| Verify | `debugging-and-error-recovery`, `browser-testing-with-devtools`, `accessibility-engineering`, `performance-optimization`, `security-and-hardening` |
| Review and merge | `code-review-and-quality`, `code-simplification`, `git-workflow-and-versioning`, `prepare-pr`, `pr-review-and-merge-policy`, `setup-auto-merge`, `constraint-driven-development`, `enforce-rules-with-hooks` |
| Operate | `ci-cd-and-automation`, `observability-and-instrumentation`, `shipping-and-launch`, `deprecation-and-migration`, `documentation-and-adrs` |
| Meta | `using-agent-skills` (maps tasks to skills), `skill-port` (assesses an upstream skill for adoption) |

**Agents** in [agents/](agents): `code-reviewer`, `security-auditor`, `test-engineer`, `accessibility-auditor`, and `web-performance-auditor`. `/launch` calls the first three for independent reviews; ask for the other two by name.

## Install

Claude Code loads personal skills from `~/.claude/skills/` and agents from `~/.claude/agents/`. Clone the repo and symlink each skill and agent, so a `git pull` updates them in place:

```bash
git clone https://github.com/shangkuei/engineering-skills.git
cd engineering-skills
mkdir -p ~/.claude/skills ~/.claude/agents
for d in skills/*/; do ln -sfn "$PWD/$d" ~/.claude/skills/"$(basename "$d")"; done
for f in agents/*.md; do ln -sfn "$PWD/$f" ~/.claude/agents/"$(basename "$f")"; done
```

You can link only the workflow skills you want; shared reference files are copied into every skill that needs them. Many skills point to other skills or agents, so link those too to be sure the pointers work. Entry skills, `using-agent-skills`, and `skill-port` need other parts of the pack. Link each entry skill together with the skills it loads; for `launch`, also link the agents and `doubt-driven-development`.

After a pull that adds or renames a skill or agent, run the two `for` lines again from the clone, because the pull doesn't create the new link. A rename also leaves the old link dangling, so delete that one yourself.

To use the pack in a single project instead, copy or link the folders into that project's `.claude/skills/` and `.claude/agents/`.

### As a plugin (cloud sessions)

Cloud sessions at claude.ai/code, and cloud threads in a Claude project, don't read `~/.claude/skills/`. They load plugins enabled on your claude.ai account instead. This repo is also a plugin marketplace, so add it there:

1. Open claude.ai/customize/plugins and choose **Add > Add marketplace**.
2. Enter `shangkuei/engineering-skills`, then add the `engineering-skills` plugin.
3. Start a new session. Skills are namespaced as a plugin's are, for example `/engineering-skills:spec`, and so are the agents.

In a terminal, on a machine that doesn't keep the symlinks, the same plugin installs with:

```bash
claude plugin marketplace add shangkuei/engineering-skills
claude plugin install engineering-skills@engineering-skills
```

The plugin doesn't follow `main` the way the symlinks do: on claude.ai, use the marketplace's **Check for updates** or turn on **Sync automatically**; in a terminal, run `claude plugin update engineering-skills@engineering-skills`.

A plugin enabled on claude.ai also syncs into terminal sessions signed in to that account, as `engineering-skills@synced`. On a machine that keeps the symlinks, turn that copy off, or every skill shows up twice:

```bash
claude plugin disable engineering-skills@synced
```

## Usage

Type an entry skill as a slash command, for example `/spec`, `/plan`, or `/build auto`. Everything else triggers from the task itself: ask Claude to "find out why this test started failing" and it reaches for `debugging-and-error-recovery`. If you are not sure which skill fits, ask for `using-agent-skills`.

## Checks

| Command | What it checks |
| --- | --- |
| `scripts/check-shared-refs.sh` | Copies of each shared reference file are identical across skills. |
| `python3 -m unittest discover -s evals/routing -v` | Unit tests for the routing eval, the git hooks, and the agent guard pass. |
| `python3 -m unittest discover -s skills/setup-auto-merge/scripts -v` | Unit tests for `merge-pr` pass. |
| `python3 evals/routing/route_eval.py ...` | Which skill `claude -p` picks first for a set of prompts. See [evals/routing](evals/routing/README.md). |

The routing eval calls the Claude API, so it needs the `claude` CLI signed in.

## Credits

This pack is built on other people's work. [docs/upstreams.md](docs/upstreams.md) records each source, the commit it was pinned to, and what was adopted.

- [Addy Osmani's agent-skills](https://github.com/addyosmani/agent-skills), MIT. The baseline skills and agents.
- [Matt Pocock's skills](https://github.com/mattpocock/skills), MIT. Ideas ported into `code-review-and-quality`, `interview-me`, `prepare-pr`, and `planning-and-task-breakdown`.
- [nolte/claude-shared](https://github.com/nolte/claude-shared), MIT, and [obra/superpowers](https://github.com/obra/superpowers), MIT. Merge gates, PR template, and review handoff ideas ported into `pr-review-and-merge-policy`.

Upstream license texts are kept in [docs/licenses](docs/licenses).

## License

[MIT](LICENSE). Ported material keeps its upstream copyright and license notices.
