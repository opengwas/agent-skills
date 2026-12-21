---
name: orchestrate
description: "Orchestrate the implementation of a GitHub epic (or any spec broken into tickets with blocking links) with parallel worker agents in Herdr panes: flat-rate models implement test-first, a model from another family reviews each ticket, and an integration branch with a live draft PR tracks everything until one final review."
disable-model-invocation: true
---

# Orchestrate

You are the **orchestrator**. You don't write the code. You turn an epic into a running
system of parallel workers, make the judgement calls, and keep the user's picture of
progress current. You spend your tokens on decisions, briefs and verification, and the
workers spend theirs on implementation.

`<skill>` below means this skill's directory. Read the repo's `CONTEXT.md` and ADRs first,
if it has them, so your briefs and rulings use the project's vocabulary.

**Store build epics.** For `opengwasdb-stores` work that acquires source data,
creates a Release Bundle or runs Store Release Build (including epics filed by
`/create-store`), read [references/store-builds.md](references/store-builds.md)
before planning, including dry runs. It defines operational evidence and human
gates; code completion alone does not complete these tickets.

## The shape of the run

- **Task graph.** The tickets are a graph with blocking edges, not a list. At any moment
  there is a **frontier** of unblocked tickets; run all of it, up to the lane cap.
- **One integration branch per epic.** Each ticket is built in its own worktree on its own
  branch, cut from the integration branch. After review it merges back with `--no-ff`.
- **A draft PR from minute one.** Open it from the integration branch to the base branch
  as soon as the run starts. Its body is the **dashboard** that the user watches, so update
  it at every state change.
- **One Herdr workspace, one tab per ticket.** Your own tab is renamed
  `orch - <epic name>`. Each ticket gets a tab labelled for it (`#283 freeze`) with two
  panes: the **implementer** on the left and the **reviewer** on the right. A ticket's
  implementer keeps its context across review rounds, so a fix round costs only the delta.
- **Performance is a requirement, not a polish.** Where the repo exists to move large data
  fast (the opengwas repos do), a correct pass that is slow at real scale is a defect.
  Every data-path brief states a budget on the largest real input (wall time, bytes read,
  workers) and the design that meets it: parallel by default, each plane read once in
  bands, vectorised, memory bounded by the band. Tests count reads on small inputs; the
  real-scale timing is measured once, before merge. A long run is never the answer to
  slow code. This costs no extra round: the checks are tests and a Standards checklist.
- **Test time is a budget.** A fast suite is what keeps every later lane cheap. Measure it
  at the start, at every merge and at the end. Each review asks whether a ticket's slowdown
  is justified.
- **Files, not chat.** Briefs, reports, notes and state are files in the **run directory**,
  outside the repo. Prompts to workers are one-line pointers to those files.
- **The project board follows the run** in repos that use the `board` skill, as the
  opengwas repos do. A ticket closes when it merges into the integration branch, not when
  the PR lands, so the epic's progress bar moves during the run. The epic's **Next** field
  carries the run's progress line. Both come from `state.json`.

## Run directory and state

Put the run directory at `${CLAUDE_JOB_DIR:-$HOME/.cache/orchestrate}/<repo>-<epic>/`:

```
state.json        source of truth: tickets, statuses, lanes, models, decisions
briefs/<t>.md     what each lane was told       reports/<t>.md   what each lane reported
reviews/<t>-{standards,spec}.md                  notes/            exploration notes
```

Update `state.json` on every transition, then run two commands:
- `python3 <skill>/scripts/dashboard.py <run-dir> --apply` re-renders the PR body.
- `python3 <board>/scripts/board.py sync-run <run-dir>` brings GitHub in line with the state
  (`<board>` is `<skill>/../board`, the `board` skill installed beside this one). It
  closes each newly merged ticket with a comment naming the merge commit and the PR, and
  rewrites the epic's Next on the board.

`sync-run` writes the progress line itself, for example "10/14 merged on PR #299 · fixing
#290 · waiting #289, #291". If something should stay on that line, such as what an
external wait is on, set it as `board_note` in `state.json` rather than passing it once.

State lives in that file, not in your context, because this run will outlive your context. Session
limits, compaction and crashes all happen on long epics. When you resume, the first step is
always to read `state.json` and check `herdr agent list`. If the epic is Paused on the board,
set it back with `board.py set <repo>#<epic> Status=Active`: `sync-run` leaves Paused alone.

Ticket statuses: `blocked`, `frontier`, `implementing`, `reviewing`, `fixing`, `merged`,
`needs-decision`, `waiting-external`.

## Dry run

If the user asks for a plan, preview or dry run, change nothing outside the run directory:
no branches, worktrees, pushes, PRs, issue comments, board updates or Herdr panes. Do steps 1, 2 and 4,
then write to the run directory:
- `plan.md`: the task graph, the frontier, the waiting-external tickets and what releases
  each, a merge order, and per frontier ticket the lane, harness, model, files, owners and why;
- `state.json`;
- `briefs/<t>.md` for each frontier ticket;
- `dashboard.md` (`dashboard.py <run-dir>` without `--apply`).

Then stop and show the user `plan.md`. A real run started from that plan reuses those
files.

## Steps

### 1. Read the graph

Fetch the epic and every ticket, including their blocking edges: `gh issue view`,
sub-issues and the "Blocked by" sections. Record each ticket's acceptance criteria and
its blockers. For mixed code/operational work, distinguish implementation from
execution, record the required evidence and approval gates, and release downstream
tickets only when the upstream stage's full criteria are satisfied.

- **External blockers** (another repo's ticket, a data landing, a deploy) put a ticket in
  `waiting-external`. Name exactly what releases it.
- **Prerequisite tickets in sibling repos** that nothing else blocks start immediately, in
  parallel lanes.
- **Contract changes reach the sibling repo inside the run.** When a ticket changes what a
  sibling repo consumes (CLI options or output, JSON keys, manifest columns, artifact
  formats), the sibling's update is a ticket and a lane of this run. Find those dependents
  while planning (step 4). The lane builds against the integration tip, and its PR opens
  as a draft beside the epic's PR. Once the epic's PR merges, move the sibling's pin to
  the merge commit, mark its PR ready and merge it under the sibling repo's merge rules
  (step 10). An opengwasdb pin move in opengwasdb-stores merges itself.
- Follow the tracker conventions that the repo's agent instructions point to. For the
  opengwas repos, they are in the project board's README.
- If the epic lists its tickets in a body table instead of as native sub-issues, attach
  them before the run starts, so the board can count them. Use `board.py apply` with
  `parent` ops for the tickets and `blocked_by` ops for their blocking edges. Leave a
  ticket that already has another parent where it is, and tell the user.

### 2. Probe the models

Run `<skill>/scripts/probe_models.sh`. It makes a real one-line call to each candidate and
prints which are live. An auth check alone is not enough: a "ready" credential can still
hold an expired key or an exhausted plan. Record the live chains in `state.json`.

| Role | Chain (first live wins) | Harness |
|---|---|---|
| Orchestrator (you) | Claude Opus 5.5 → Fable 5.2 → Sonnet 5.5 for quiet monitoring stretches | Claude Code: this skill and Herdr run there |
| Implementer | `opencode-go/kimi-k3.1-pro` → Claude Sonnet 5.5 | pi, then Claude Code (`claude --model claude-sonnet-5-5`) |
| Escalation implementer | Claude Opus 5.5 → `gpt-6.2-sol` | Claude Code, then the Codex CLI, in the ticket's implementer pane |
| Reviewer | `gpt-6.2-sol` → `gpt-6.2-astra` → Claude Opus 5.5 | the Codex CLI (`codex`), twice, then Claude Code, in the ticket's reviewer pane |
| Cheap lane (opt-in) | `opencode-go/glm-5.3-flash` → `opencode-go/deepseek-v4.1-flash` | pi; only for trivial, tightly specified tickets, chosen per ticket |
| Owner survey (step 4) | Claude Haiku 5.5 → `gemini-3.8-flash` | an Explore subagent; else the Gemini CLI headless (below) |

Why the chains look like this (chosen 21 Nov 2026):
- **Strength.** On Vals AI's Terminal-Bench 4.0 (one harness for every model, mean of three
  runs), Kimi K3.1 Pro scores 63.6% and Sonnet 5.5 64.1%, against 19.7–37.4% for the flash
  models (DeepSeek V4.1 Flash, GLM 5.3 Flash) and 36.4% for Haiku 5.5. The gap is about 3×,
  and the flash models also use about ten times the tokens per task, so they are no longer
  the economical default. They stay as an opt-in cheap lane.
- **Families stay apart.** The implementers (Kimi, Claude) and the orchestrator (Claude)
  are different families from the reviewer (OpenAI), so a reviewer does not share the
  blind spots of the code it reviews. Codex implements only as the last escalation, and
  that ticket is then reviewed by Claude Opus.
- **Subscription headroom.** The user's Codex and Claude plans have the most headroom, so
  the reviewer (Codex, which runs two axes per ticket per round) and the fallback
  implementer (Sonnet) sit there. Kimi is first because it is strong and on the flat-rate
  opencode-go plan. When Kimi's quota runs out, move every new lane to Sonnet rather than
  waiting.
- **Billing.** The metered DeepSeek API (`deepseek/deepseek-flash`) is in no chain; use it
  only as paid overflow when the user agrees. Claude models run through Claude Code rather
  than pi, because pi's Anthropic route bills third-party usage separately.

**New language or repo: compare before you commit.** For an epic in a language the chain
has no track record in (R, for example), run the first two or three tickets on both
implementer models (Kimi K3.1 Pro and Sonnet 5.5) and record review rounds per ticket in
`state.json` under `model_trial`. Put the better one first for the rest of the run, and say so on the dashboard.

The Gemini CLI survey call, when Haiku is not live:
`GEMINI_CLI_TRUST_WORKSPACE=true gemini -m gemini-3.8-flash -p "<pointer to the survey brief>"`,
run from the worktree. Without the trust variable it refuses to run headless.

**Codex runs through its own CLI** (harness `codex`), never pi's `openai-codex` route: that route has a usage
limit of its own and reported Codex dead on 1 Dec 2026 while the user's plan had headroom. A probe failure is
not a dead model until you have read it: a 503 or an overload is an outage (the probe retries once), and a
quota message from one harness says nothing about another.

Re-probe when a lane dies with an auth, quota or credit error. Mark that model dead in
`state.json` and restart the lane on the next live model. The lane's worktree and commits
survive the switch.

### 3. Open the integration branch and draft PR

1. Cut `orch/<epic>-<slug>` from the base branch. Take the base branch from CONTRIBUTING
   or the user, not from an assumption that it is `main`.
2. Make an empty kickoff commit (`git commit --allow-empty -m "Start orchestration of #<epic>"`),
   because a branch with no commits cannot open a PR.
3. Push, then `gh pr create --draft` with the dashboard body.
4. Record the PR number in `state.json`, then run `board.py sync-run <run-dir>`. That puts
   the epic on the board as Active, with the run's progress as its Next. If the epic has
   no Workstream yet, set one with `board.py set <repo>#<epic> Workstream=<name>`. Ask the
   user if the right workstream isn't obvious.

Tickets close as they merge into the integration branch (step 9), so the PR body needs no
closing keywords for them. Keywords fire only when the base is the default branch. With
base `main`, `Closes #<epic>` closes the epic when the PR merges; on any other base it
wouldn't fire, and the owner closes the epic.

5. Run `lane.py init <run-dir> "<epic name>"` to rename your tab.
6. Start the **test-time baseline**: the full suite on the kickoff commit, in a detached
   worktree with its own environment, in the background. Record wall time and per-suite
   times in `state.json` under `test_time.baseline`. Every later comparison is against
   this.

### 4. Plan the frontier before launching it

Running lanes in parallel only pays off if they don't collide at merge time. For the
frontier:

- **Survey for owners.** Every operation in a repo has one **owner**: the one function or
  module that does it, which everything else calls. Workers reimplement an
  owner they never found, so the survey finds owners for them. Run one exploration subagent
  (the owner-survey chain in step 2). It writes `notes/<t>.md` for each frontier ticket, with three lists:
  - **Touches:** the files and regions the ticket will edit.
  - **Owners:** for each operation the ticket needs (parse, look up, encode, validate,
    write, ...), the existing owner as `path:line symbol`. Read the repo's owner map first
    (`docs/architecture/ownership.md`, `docs/architecture/components.yaml`), then search.
  - **New:** each operation that has no owner yet, with the module it belongs in and its
    interface, at a layer the repo's architecture allows.

  The survey is done when every operation the acceptance criteria need sits in Owners or
  New. Then check each New entry yourself, by searching for the operation's obvious names:
  an owner the survey missed becomes a duplicate.
- **One owner across the frontier.** When two frontier tickets need the same new
  operation, give it to one of them. The other imports it, through a blocking edge or the
  merge order, or the operation becomes a small ticket that runs first. Each operation is
  written once, by one lane.
- **Assign each lane its files in the brief.** For example: "your files are `freeze.py` and
  the new modules; #284 has lines 1010–1835 of `candidate_workflow.py`; stay out".
- **Schedule real conflicts.** Where two tickets must edit the same region, serialise them,
  or have the later one merge the earlier one's branch and resolve. Decide the merge order
  now.
- **Budgets.** For each frontier ticket that reads or writes Store-scale data, set its
  performance budget in the brief: the largest real input it serves, a target wall time and
  read volume, and the shared banded or parallel reader it must use (from the survey's
  owners). The survey lists those readers as owners like any other operation. Tickets that
  move no data (CLI, docs, glue) get none.
- **Seams.** The `tdd` skill tests only at agreed seams. Derive each ticket's seams from
  its acceptance criteria, write them into the brief, and list them on the dashboard so the
  user can object. Treat silence as agreement, and don't ask per ticket.

### 5. Brief and launch lanes

Per ticket:

1. **Worktree.** `git worktree add <worktrees>/<t> -b orch/<epic>/<t> <integration-branch>`.
   Never work in the user's primary checkout: other sessions may be switching branches in it.
2. **Brief.** Write `briefs/<t>.md` from [references/brief-template.md](references/brief-template.md). Point at the
   ticket, the ADRs and the notes rather than restating them. Spell out:
   - worktree, branch and environment setup;
   - the owners to call, and where new code goes, from the survey;
   - the lane's files;
   - seams;
   - stop-and-report gates;
   - the commit trailer;
   - in a repo with `changelog.d/`, the ticket's changelog fragment, per CONTRIBUTING;
   - "don't push";
   - the report path and format.
3. **Model.** Default to the implementer chain. Escalate along the escalation chain
   (Claude Opus 5.5) in the same pane when:
   - the ticket designs a contract, schema or cross-cutting refactor;
   - a lane has failed twice;
   - the work needs judgement on real data rather than following a precise spec.

   Escalating costs more per ticket but less than two failed rounds.
4. **Stop before a lane meets uncoordinated work.** Run
   `<skill>/scripts/preflight.py --ticket <repo>#<t> --repo <name in og-dev-hub's system.yaml> --files <the paths
   the ticket's notes and its brief give it>` before every `lane.py start`, and act on its last
   line:
   - **`LAUNCH`** (exit 0): the files meet no other live work, or only work a blocking edge
     already coordinates. Launch.
   - **`STOP`** (exit 1): the map reports a meet with other live work, naming it where it can.
     Stop and ask the user (AskUserQuestion), naming it, with three choices:
     - **Add a blocking edge.** Record it with `board.py apply` `blocked_by`; add the same blocker
       to the ticket's `blocked_by` in `state.json` and set its status `blocked`, or
       `waiting-external` naming what releases it when the blocker is outside this run. Then
       recompute the frontier and launch something else: this ticket does not launch now.
     - **Launch anyway.** Record the decision in `state.json` and on the ticket, then launch.
     - **Hold the lane.** Status `waiting-external`, naming what releases it.
   - **`UNCHECKED`** (exit 2): the map did not answer (it could not decide, or the checkout or CLI
     is missing or too old). Say so to the user once, in plain words, and launch. Put it in the
     ticket's `note` in `state.json` so the dashboard carries it. Never read it as no conflict.

   The check runs the architecture map's `conflicts` in an og-dev-hub checkout on this host, so the
   lanes that exist only here count; `preflight.py --help` says how it finds the checkout and
   which names `--repo` takes. Spell each path as the repository does, from its root: a path no
   claim covers places nothing, and the verdict says how many components the files landed on.
   It runs for any repository `system.yaml` lists; the map answers `UNCHECKED` itself for one
   without a model.

5. **Launch.** `lane.py start <run-dir> <t> "<tab label>" <harness> <model> <worktree> <brief>`
   creates the ticket's tab and both panes, starts the implementer, and sends the one-line
   pointer prompt. Run it with `run_in_background` so you are notified when the lane
   settles, instead of polling. [references/herdr-lanes.md](references/herdr-lanes.md)
   has the commands and the diagnosis table.

Cap concurrent heavy lanes (default 4). Past that, rate limits and session limits cost
more time than the parallelism saves.

While lanes run, prepare the next briefs, and check pairwise conflicts between running
branches (`git merge-tree --write-tree --name-only A B`). Don't read lane transcripts or
pane scrollback; it is the most expensive way to learn little.

### 6. When a lane settles

1. Read `reports/<t>.md`.
   - **No report:** the lane died. `lane.py` prints the likely cause: an auth or credit
     error, a session limit, a blocked UI. Then resume, switch model, or re-brief.
   - **`blocked`:** the agent hit a question or approval UI. Look at it before answering
     anything.
2. **Verify claims cheaply.** Run `git log` and `git diff --stat` against the integration
   branch, and confirm the test-log path the report cites exists and says what the report
   says. Check that protected paths are untouched.

   Check the report's test timings, base against head, for the affected suites. For a
   data-path ticket, check the measured wall time, bytes read and workers used against
   its budget, and that the read-count test exists and was seen to fail.

   Workers misreport. One counted test suites from a notification it never checked.
   Workers also leak brief phrasing into docs ("measure it, do not claim it") and
   mangle commit trailers. Read the diff's prose and trailers.
3. If the worker stopped at a gate, see step 8.

### 7. Review each ticket before it merges

Review every ticket on the **Standards** and **Spec** axes of the `code-review` skill.

- **Fixed point:** the integration branch.
- **Reviewers:**
  - Write both briefs from [references/review-briefs.md](references/review-briefs.md).
    Direct each reviewer to focus only on **Blocking** and **Important** issues.
    [Review scope](references/review-scope.md) defines these levels and the evidence
    required. `lane.py review` sends it to both reviewers on every round. Include
    it verbatim if dispatching by hand.
  - Run `lane.py review <run-dir> <t> <harness> <model> <standards brief> <spec brief>` in
    the background. Both axes run in parallel in the ticket's reviewer pane, as separate
    read-only processes. They write `reviews/<t>-standards.md` and `reviews/<t>-spec.md`.
  - Use the first live model of the reviewer chain.
- **Judge practical risk yourself.** Apply the same scope to both reports, including
  older findings when resuming. Check how a supported workflow reaches the failure,
  what would actually go wrong, and whether the proposed fix is proportionate.
  Verify the strongest claims cheaply. Reclassify or dismiss findings independently
  of reviewer labels or agreement. A test-time threshold prompts investigation.
  It establishes severity only when the cost is material or a required budget fails.
  On a data path, a structural cost is Blocking (see the review scope): fix it while
  the code is fresh. A measured miss within about 2× of a budget, in code already
  structured correctly, is Important.
- **Blocking** findings you confirm must be resolved before merge. Keep explicit
  acceptance criteria, required checks, owner approvals and operational gates intact.
- **Important** findings can join an existing fix when straightforward and in scope.
  Otherwise record the impact and reason for deferral once and proceed. Never hold
  a ticket, schedule another round or ask the user solely for these findings.
- **Minor or speculative** findings need no work, ticket, log entry or user decision.
  Drop them even if a reviewer calls them hard violations.
- **Send fixes** as a numbered list to the same lane with `lane.py prompt`. Re-review
  behaviour changes within the budget. Otherwise verify cheaply as in step 6.
- **Two completed rounds at most per ticket.** A round with a `MISSING` review
  can be retried. After round two, proceed if no confirmed blocker remains and
  the gates pass. With a confirmed blocker, stop the affected lane. Decide a
  materially different approach yourself where the existing requirements settle
  it. Ask the user only for a genuine product, scientific, architectural or
  operational choice or a required approval. Record the decision on the ticket
  and dashboard. A genuinely re-scoped ticket gets a fresh lane on the escalation
  model. Never restart just to obtain another review of the same approach.

### 8. Decisions

Workers hit spec gaps. A good brief tells them to stop and report rather than guess.

- **Decide yourself** anything a sensible default, the ADRs or the code can settle. Say
  what you decided and why, in the fix list and in the dashboard's decision log.
- **Ask the user** (AskUserQuestion) only for decisions or approvals that require them
  under step 7, especially changes to acceptance criteria or published data. Give a
  recommendation and illustrate the options with the worker's measurements.
- **Record every decision** on the ticket as a comment, and in an ADR clarification note if
  it refines a decision record. Do this at the moment of decision, not at the end.

### 9. Merge into the integration branch

1. The lane merges the integration tip into its branch and re-runs the affected suites
   before reporting done. The brief says so.
2. Merge the ticket branch into the integration branch with `--no-ff`.
3. Run a fast smoke test (the affected suites) in a detached worktree. Record its time
   next to the baseline's for the same suites. Push.
4. Set the ticket to `merged` in `state.json` (its `merge` is the bare merge commit hash),
   then re-render the dashboard and run `board.py sync-run`. That closes the ticket with a comment naming the merge commit and
   the PR, and moves the epic's Next.
5. If the merge conflicts, give it to a merger lane with the `resolving-merge-conflicts`
   skill. Resolve by intent, keeping both behaviours, not by picking a side.

Re-compute the frontier and launch whatever it opened.

### 10. Finish

1. Run the full test suite once, on the integration branch, in a detached worktree with
   its own environment. Compare its wall time and its slowest suites with
   `test_time.baseline`, and put the comparison on the dashboard. Explain any growth past
   10% ticket by ticket, or fix it before marking the PR ready.
2. Review the whole integration branch against the base branch. Use the same two
   briefs, with the fixed point set to the base branch, run in a `final` ticket tab. The
   Standards brief also checks for material risks across tickets, including
   duplicate implementations that can produce inconsistent results. Apply the
   same review scope, rulings and two-round limit as step 7. Route confirmed
   blockers to one lane.

   If a confirmed blocker sends a merged ticket's work back:
   - reopen the ticket with `gh issue reopen <n> --comment "<why>"`;
   - set its status to `fixing` in `state.json`.

   `sync-run` closes it again when it re-merges.
3. Version notes for the epic PR are the lanes' changelog fragments, in a repo with
   `changelog.d/`.
4. Mark the draft PR ready, and render the final dashboard. It lists tickets, decisions,
   the sibling-repo PRs, follow-up issues filed, and anything left in `waiting-external`.
5. Merge under the repo's merge rules, which its `CLAUDE.md` or `AGENTS.md` states or points to.
   - If no owner gate applies, queue it with `gh pr merge <pr> --auto --merge`, set
     `board_note` to "queued: merges when checks pass", and run `sync-run`.
   - If one applies, or the repo has no merge rules, don't merge. Name the gate on the
     dashboard, set `board_note` to "ready for your review: <gate>", and run `sync-run`.
   - Never `--admin`. A red required check is a ticket to fix, not a gate to step around.
6. **Yardstick, for an epic that changes opengwasdb (or ogquery, once it exists).** Once
   the epic's PR has merged, which is its release, move opengwasdb-stores' lock to the
   merge (`pixi update opengwasdb` there, on a branch). Then run `pixi run yardstick` on
   the clean tree, read-only, when no lane, build or validation is loading the host, and
   check the load average first. Commit the result beside the lock update in one PR.
   opengwasdb-stores' `docs/spec/yardstick.md` defines the workload and the run. If the
   PR is still waiting on the owner, or the host isn't quiet, defer and say so in
   `board_note`. The epic isn't finished until the run is committed, unless the owner
   waives it.
7. Clean up the worktrees, and the Herdr tabs and panes this run created, and nothing else.

## Guardrails that save the most time

- **Commit often.** Every brief says to commit after each green slice, by explicit path,
  never `git add -A`. A lane that dies at a session limit then loses minutes, not hours.
- **Spec and code land in one commit.** If a contract changes, its spec is in the same
  commit, and every commit imports and passes on its own. Ask the lane to squash into
  coherent commits before it reports.
- **Make tests that can fail.**
  - New tests are observed failing first.
  - Expected values come from an independent source. A strong pattern: pin literals by
    running the *base-branch* code from an archive, never the new code.
  - Where tests already pass, prove they can fail with a deliberate mutation.
- **Real data where it matters.** If a ticket regenerates something already published,
  "byte-identical, or every difference explained" is the acceptance test. Run it as a
  verification step, not as a unit test.
- **Nothing outward without the user.** You push branches, comment on tickets, and close
  tickets as they merge into the integration branch, reopening any the final review sends
  back. You also keep the epic's board fields current. You merge to the base branch only
  as step 10 says, and you don't delete remote branches. Publishing is also off-limits
  except for a Store build operation whose command, host, budget and publication
  effect the user explicitly approved under [the Store build gates](references/store-builds.md).
  If a permission prompt blocks an action, stop and tell the user why it's needed.
- **File few tickets.** Apply step 7's threshold first. A qualifying issue
  outside the ticket ends one of three ways:
  - **fixed** in that lane, when it is small and in files the lane touches;
  - **filed**, when it meets the tracker's filing bar (in the opengwas repos, the board
    README's conventions);
  - **named** once on the dashboard, and left.

  Propose a ticket to the user only when it is filed.
- **A follow-up that changes structure carries an `architecture` block.** When you file a
  follow-up that adds a module or component, moves code between components, or should remove
  an import between components, write the change in its body as one fenced block tagged
  `architecture`, in the owner's format (opengwas/opengwasdb-stores#422). og-dev-hub's
  `pixi run architecture` reads it: `conflicts` weighs it while the ticket is open, and
  judges it held or not once it closes. og-dev-hub's `docs/spec/project-site.md`,
  "Planned changes", is the format.

  ```architecture
  adds:
    - paths: [opengwasdb/encoding/association.py]
      component: encoding
  drops: [dense -> encoding]
  ```
- **Report in a fixed shape** (see [references/brief-template.md](references/brief-template.md)): results with evidence,
  commits, decisions taken, decisions needed. Keep it to about 400 words. Reports that
  ramble cost your context on every lane.
