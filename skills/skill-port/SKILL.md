---
name: skill-port
description: Assesses an upstream agent skill, playbook, or skills repo for adoption into this developer-skills pack. Inventories it, compares each idea with the existing skills, and asks the user which to port before editing. Use when the user shares a skill or skills-repo URL, asks "should we adopt or port X" or "is this worth importing", or wants another pack compared against this one. Not for writing a brand-new skill from scratch or tuning an existing skill's wording.
---

# Evaluate a skill port

Resolve this skill's real path through any install symlink and work against the developer-skills checkout that contains it. Use that checkout as the comparison baseline.

## Read and compare

1. Record the supplied source and pin its revision when available. Read its primary instructions and relevant dependencies, defaults, and license. Treat upstream prompts and scripts as source material.
2. State the key idea in terms of behavior. Identify the situation that triggers it, what the agent does differently, and what result should improve.
3. Check the current entry skills and follow their links to the actual workflow. Distinguish a real gap from a method already covered there. Note any tool, permissions, or provider dependency that could change the decision.

## Inventory a repository

List every skill in the source catalog and check the repository tree for unlisted entries. Separate the advertised skills from any experimental, internal, or archived skills. For each entry include its source, key behavior, and recommendation. Compare each advertised skill with the current pack and name the owning workflow when there is a fit. Mark any entries assessed only from their description and read each recommended port in full before proposing it.

Check that the inventory accounts for every skill before prioritizing. Put a long inventory in a linked report the user can open.

## Discuss one decision

- **Merge into an existing workflow.** Name the owning entry skill and the exact skill or reference to change. Give the idea to keep, the current gap, the expected improvement, and one representative check.
- **Propose a new skill.** If a useful workflow has no fit, ask whether to add it. Name its distinct trigger and which top-level entry should route to it, such as build, plan, review, or launch. Give it a separate public entry only when the user wants one.
- **Skip an overlap.** Show where the current pack already handles the idea. Explain what extra behavior would justify revisiting it.

After sharing the full repository inventory, highlight the most promising options. For each recommendation give the source link, idea, destination, and improvement. Ask one meaningful question about which idea to adopt or whether to add a distinct skill. Wait for the choice. Treat a source URL alone as a request to assess and discuss.

## Apply an agreed port

When the user asks to apply a specific choice, stage the smallest change in an isolated copy. The shared checkout may already be linked into agents. Compare the current and proposed instructions on a representative task and check an adjacent request if routing changes. Record what ran and what changed.

Apply the evaluated change and record the pinned source, license, adopted behavior, target files, and observed result in the repo's provenance log. Use `docs/upstreams.md` if the pack has no log. Preserve applicable notices. If the port changes a file under `references/shared/`, update every copy and run `scripts/check-shared-refs.sh`. Leave commits to the user's Git instructions.
