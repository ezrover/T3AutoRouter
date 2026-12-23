---
name: harnessify-skill
description: Use when the user wants to package an agent CLI (Claude Code, Codex or pi) with a chosen set of skills, hooks, rules and AGENTS.md into one standalone harness command.
---

# Harnessify

Part of this repository and covered by its MIT License. Run the `scripts/` commands below from `vendor/harnessify/`.

Package a setup into one executable that runs an agent CLI already installed on the machine.

```bash
python3 scripts/build.py --agent claude|codex|pi --name NAME --out FILE \
  [--agents-md FILE] [--rules FILE_OR_DIR]... [--skill DIR]... [--hooks DIR] [--subagent FILE]... \
  [--lib DIR] [--model ID] [--effort LEVEL] [--agent-arg=VALUE]...
```

- `--skill`: a folder holding `SKILL.md`. Select only the skills the harness needs.
- `--hooks`: a folder holding `hooks.json` in the target agent's own format, plus its scripts; for
  pi, extension `.ts` or `.js` files. Commands reach the scripts through `$HARNESS_HOOKS`. Hook
  formats are not translated between agents; write one folder per agent.
- `--subagent`: an agent definition file, Claude only. A skill or subagent that pins `model` or
  `effort` overrides the session flags; strip those lines from a copy to test one setting.
- `--model`, `--effort`: the harness's default session settings. A flag given at run time wins. Take them from the project's own model rules and measured results.
- `--lib`: code that hooks and skills share, reached at `$HARNESS_ROOT/lib`.
- `--agent-arg`: a default argument for the agent, one value per flag (`--agent-arg=--tools
  --agent-arg=Read`). Never a secret: the file is readable by anyone holding it.
- `--agents-md` and `--rules` are joined, in that order, into the agent's instructions.

`FILE` needs Python 3 and the agent CLI on the target machine. Arguments pass through to the agent.
It unpacks to `~/.agent-harness/NAME/` (override: `AGENT_HARNESS_HOME`); builds that
no session is using and nobody launched for seven days are removed. A running session keeps its
build, so restart it after a rebuild.

## Behaviour that must happen goes in a hook

Instructions are a request; a hook is the guarantee. A small model told to relay a hook's report
answered the user's question instead, even with the rule repeated on each message.

- Do the action in the hook and block the prompt (`{"decision": "block", "reason": ...}`); deny a
  forbidden tool in `PreToolUse`.
- Gate an action that raises privilege on the hook input's `permission_mode`.
- Keep a one-off action's state in a file keyed by session, so a follow-up does not repeat it.
- Test with a prompt that tempts the model to break the rule, and check the side effect, not the
  reply text.

## Before handing over

1. Ask which skills, hooks and rules to include if the user has not said. Never bundle
   credentials: the build copies the folders it is given.
2. Verify the built file until it prints `PASS`:

   ```bash
   python3 scripts/verify.py FILE [--prompt TEXT] [--require HOOK_EVENT]... \
     [--expect-block HOOK_EVENT]... [-- HARNESS_ARGS]
   ```

   Run it in the project the harness works on. Its default prompt exercises hooks that match Bash,
   Read, Edit or Write. For a hook on another tool, or with an `if` filter it
   cannot meet, give a `--prompt` that calls the tool and
   `--require` the event. Name a hook that blocks by exit code 2 in `--expect-block`: a missing
   script exits 2 as well. For pi there is no automatic check: run one prompt with `--mode json` and
   confirm an extension's side effect.
3. Run one real task end to end, including any subagent, browser or MCP route it needs.
4. To claim the harness is better, run the same task with and without it, or against the current
   process, and compare. Fix model and effort on both sides.

## Comparing runs fairly

- Test on a copy with no earlier output: results, caches, evidence folders, scratch notes.
- Point hardcoded scratch paths at the run's own folder, and search the run's tool calls afterwards
  for paths outside it.
- Have a fresh session review the work, and name a same-family review a self-review.

## Model and effort

Take them from the project's own rules first. A skill or subagent pin overrides the session
default, so check each. Higher effort costs several times more: measure both on your task before
choosing.

## Running inside T3 Code

- Set a `claudeAgent` provider instance's `config.binaryPath` in `~/.t3/userdata/settings.json` to
  the built file. T3 adds its own flags after the launcher's.
- Messages sent through T3's tools start with a `[T3 Code: ...]` notice; strip it before a hook
  reads the start of a prompt.
- A blocked prompt appears as a system notice and returns no reply.
- Pass `--provider` and `--model` when the harness starts threads.
- T3's own tools, the harness's rules and its skills work there. T3 replaces
  `--append-system-prompt`, so the launcher delivers Claude rules as a `CLAUDE.md` folder instead.

## Isolation limits

- `claude`: user, project and local settings, configured MCP servers, inherited plugin folders, auto
  memory and bundled skills are not loaded; the login is kept. A few skills from built-in plugins and
  organisation policy still apply. Set `CLAUDE_CODE_DISABLE_AUTO_MEMORY=0` or
  `CLAUDE_CODE_DISABLE_BUNDLED_SKILLS=0` to get those back. A `CLAUDE.md` in a folder passed with
  `--add-dir` is loaded. For a task that needs an MCP server, pass `--mcp-config FILE`.
- Permissions are not preset: a one-shot run needs `--permission-mode` and `--allowedTools` for the
  tools its task uses.
- `codex`: uses its own `CODEX_HOME` with a link to `~/.codex/auth.json`. Skills in
  `~/.agents/skills` still load. A new or changed hook runs only after it is trusted in `/hooks`.
  For unattended runs, and only if the user agrees, build with
  `--agent-arg=--dangerously-bypass-hook-trust`; it also runs untrusted hooks of the project the
  harness is started in.
- `pi`: uses its own agent folder with links to the user's `auth.json` and `models.json`. Only the
  bundled skills and extensions load.
- To add another agent, write a function in `scripts/launcher.py` after checking that CLI's own
  isolation options.
