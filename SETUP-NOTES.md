# What changed and why (read this first)

Copy the contents of this folder over your repo root (same paths), review with `git diff`, commit.
The repo files are in Polish to match your project; these notes are in English.

## File by file

| File | Change | Why |
|---|---|---|
| `CLAUDE.md` | Added the clean-room model section, immutable test data rule, rule-format rule, AI-failure log rule. Moved human-only steps out. | `CLAUDE.md` is loaded every turn, so it holds only what Claude must always know. Claude cannot switch accounts or run `/clear`, so those steps live in `STATUS.md` under "Przekazanie". It also states that subagents do NOT see it. |
| `agents/legacy-tracer.md` | One topic per run, mandatory rule format (`file:method`, formula/snippet, confidence), 10-line return limit. | A wrong rule that sounds right is the biggest risk in AI reverse engineering. Quoted evidence and a confidence level make wrong rules easy to spot. The return limit protects your main context, which is the whole point of subagents. |
| `agents/spec-implementer.md` | Added "expected CSVs are immutable", "do not guess from memory of ProjectLibre", gaps go to STATUS, 10-line return. | Without these, an agent that cannot match the output may edit the expected file, or fill gaps with half-remembered knowledge. |
| `agents/diff-investigator.md` | Now diagnoses only, no code edits. Fix the FIRST divergence first. Logs wrong rules to `ai-failures-log.md`. | Restores the guarantee that only `legacy-tracer` and `diff-investigator` see Java, and the implementer never does. Later diffs are often just consequences of the first one. |
| `settings.json` | Deny Edit/Write on `legacy-java/**`, `golden-tests/expected-csv/**`, `golden-tests/inputs/**`; allow `npm test` and `diff_csv.py` without prompts. | Turns "please don't" into an actual permission rule. |
| `commands/trace.md`, `commands/diff.md` | New slash commands `/trace <topic>` and `/diff <S\|M\|L\|K>`. | One command runs your whole loop (diff -> diagnose -> fix -> re-diff) instead of retyping it. `$ARGUMENTS` is replaced by what you type after the command. |
| `docs/STATUS.md` | Single stage value, Decisions, Don't-repeat, structured discrepancy format, handoff section. | A new session or account has zero memory. "Decisions + why" stops it from re-deriving things, and "don't repeat" stops repeated dead ends. |
| `docs/ai-failures-log.md` | New, with a template. | Your `ai-workflow.md` needs examples of AI failures. Logging each one when it happens is much easier than remembering them at the end. |

## Limits you should know

1. **`deny` rules cover Claude's built-in Edit/Write tools, not everything.** An agent with Bash could still change a file with something like `sed -i`. The agents' prompts also forbid it, but for a hard guarantee use the clean-room clone below.
2. **`settings.json` is global, not per agent.** It cannot say "the implementer may not READ `legacy-java/`". That is why the clean-room clone exists.
3. **Because of the deny rules, you create the golden CSVs and inputs yourself** (from ProjectLibre). Agents cannot write them, which is the point.
4. Check the rules took effect with `/permissions` inside Claude Code. Rule syntax can change between versions, so verify rather than assume.

## Optional: a real clean room for the implementer

Run `spec-implementer` from a second clone that does not contain the Java at all:

```bash
git clone <your-repo-url> ../engine-room
cd ../engine-room
git sparse-checkout set --no-cone "/*" "!/legacy-java/"
```

Open Claude Code in `engine-room` for implementation work and in the original clone for tracing. Share state through git (`git pull` / `git push`), since `docs/` is the channel between them. I haven't run this against your repo, so test that `legacy-java/` is really absent after the checkout.

## How to use it day to day

1. `/trace calendars` (then dependencies, constraints, cpm, costs), one topic each.
2. Implement from the docs in the clean-room clone.
3. `/diff M` after each engine step; every wrong rule it finds goes into `ai-failures-log.md`.
4. Commit after every step; update the stage in `STATUS.md` before switching accounts.
