# Reviewer briefs

Write each brief to `briefs/<n>-review-{standards,spec}.md`. Run the two axes
independently with the reviewer chain in SKILL.md. Use the same templates for
ticket reviews, re-reviews and final review, changing the comparison base as needed.

Both reviewers receive [the shared review scope](review-scope.md) automatically
through `lane.py review`. Include that text in any manual dispatch. Use the
`code-review` skill for review techniques. The shared scope governs which issues
to investigate and report. Prefer a few concrete checks of real workflows over
lists of hypothetical failure modes.

## Standards reviewer

```markdown
# Standards review of #<n>

Work read-only in `<worktree>`. Review `git diff <integration>...HEAD` and
`git log <integration>..HEAD --oneline`. Focus only on Blocking and Important
issues under the shared review scope.

Read CONTRIBUTING.md, CLAUDE.md or AGENTS.md, CONTEXT.md and the relevant ADRs.
Check the owners in `<run-dir>/briefs/<n>.md` against the code and the report
at `<run-dir>/reports/<n>.md`.

Prioritise <specific supported workflows and concrete risks>.
- Check existing owners, component boundaries and the code-review smell baseline
  where they affect those risks. For duplicate logic, trace how the two paths
  could diverge and what that would change. Cite any binding rule and its source.
- Check that tests reach the relevant behaviour and would catch a material regression.
- On a data path, check cost at the largest real input: how many times each plane is
  read, whether the pass uses its workers, what it holds in memory, and the measured
  wall time against the brief's budget. Use the size arithmetic where no measurement
  exists (rows × passes × bytes).
- Compare base and head timings with the logs. Investigate growth over 20% or
  30 seconds, or a new test over 5 seconds. Account for noise and the value of
  the coverage. Report only a meaningful cost or an unmet requirement. A missing
  timing matters if it prevents verification of a required claim.

Write up to 400 words to `<run-dir>/reviews/<n>-standards.md` using the shared
severity and evidence rules. Reply with only the path.
```

## Spec reviewer

```markdown
# Spec review of #<n>

Work read-only in `<worktree>`. Review `git diff <integration>...HEAD` and
`git log <integration>..HEAD --oneline`. Focus only on Blocking and Important
issues under the shared review scope.

Read `gh issue view <n> --comments`, <binding ADRs> and
`<run-dir>/briefs/<n>.md`. Apply the latest owner decisions.

Check the implementer's decisions against the spec.
<numbered decisions from the report>

Verify the claims against the code and independent evidence.
<specific supported inputs, acceptance checks and release or recovery paths>

Trace incomplete requirements, incorrect behaviour and material scope changes
to an actual caller or contract. Cite the applicable requirement for each finding.
Distinguish a flaw in the evidence used for this ticket from a hypothetical way
to falsify an artifact outside the supported workflow.

Write up to 400 words to `<run-dir>/reviews/<n>-spec.md` using the shared severity
and evidence rules. Reply with only the path.
```

## Orchestrator ruling

Apply [step 7](../SKILL.md#7-review-each-ticket-before-it-merges) independently.
For example, a private constructor that fails only when a caller bypasses the
checked factory can be dismissed if no supported caller takes that route.
If a normal resume path reconstructs the same invalid state and silently writes
to the wrong row, that is Blocking. A repeatable, recoverable slowdown on a
legitimate input can be Important. A binding performance target still applies.
