---
name: test
description: Run test-driven development for new behavior, or the Prove-It workflow for a bug (reproduce, fix, confirm), and report verification evidence.
disable-model-invocation: true
---

# Test the behavior

Read [test-driven-development](../test-driven-development/SKILL.md).

- **New functionality.** Write a test for observable expected behavior and see it fail. For requested implementation, make the smallest change that passes and refactor with the suite green.
- **Bug fix.** Record the original failure, then confirm the same reproduction passes after the authorized fix and run the regression suite.
- **Verification only.** Run the project's applicable checks and report observed results. Keep fixes scoped to the user's request.
- **Browser-related behavior.** Follow [browser testing](../browser-testing-with-devtools/SKILL.md) on the real surface and distinguish executed checks from unrun ones.
