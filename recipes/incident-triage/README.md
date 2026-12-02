# Incident Triage

This recipe follows one fictional checkout failure twice. First, a capable
plain-asyncio agent loses its in-memory work after a process interruption.
Then the same synthetic incident, scripted planner, tools, guidance, changed
brief, approval, and fault schedule run as a Cadence Workflow.

The teaching result is preserved state and less repeated work. It is not a
speed, token, cost, or exactly-once claim.

## What the agent does

The agent starts from one failed API trace. It reads gateway logs and a
dependency graph, follows errors through checkout, payments, and ledger, accepts
operator guidance and a changed output brief, waits for approval, and writes one
keyed conclusion.

Mock mode uses a deterministic synthetic planner. The inventory wrong turn is a
deliberately scripted teaching scenario, separate from the production example.
Live mode calls a local model. No paid API or production data is used.

## Recovery demonstration at a glance

This recipe is the recommended follow-up after
[Human in the Loop](../human-in-the-loop/README.md) when you want to observe why
durable execution matters across a Worker interruption:

- **Before interruption:** The Workflow runs initial setup lookups (including
  automatic retry of a temporary HTTP 429 on gateway logs), incorporates
  operator guidance and a changed brief, and pauses in `AWAITING_APPROVAL`.
- **While no Worker is running:** Every Worker process is stopped during the
  approval wait. The Workflow remains open in Cadence with its recorded event
  history intact, and no Activity runs during the zero-worker interval.
- **After restart:** Replacement Workers pick up the open Run, replay Workflow
  history to restore state, process the approval Signal, and write one keyed
  conclusion.

**Recovery boundary:** Workflow replay reuses completed Activity results already
recorded in Workflow history instead of re-executing them. An Activity that did
not complete before an interruption may be retried according to its retry
policy, and external side effects still require an idempotency key (such as the
keyed conclusion write in this recipe).

Jump directly to the two recovery demonstrations once your environment is
prepared:

- [Run the durability rehearsal](#run-the-durability-rehearsal) for the
  self-checking Worker-kill, restart, and approval verification (plus the five
  bounded failure/ending variants).
- [Compare raw asyncio with Cadence](#compare-raw-asyncio-with-cadence) to run
  the plain-asyncio baseline beside local Cadence and inspect repeated-work
  counters.

## Requirements

- Python 3.12 or 3.13.
- The published `cadence-python-client` 0.4.1 release.
- A local Cadence server at `localhost:7833` with the `cadence-ai-samples`
  domain registered for Worker, rehearsal, variant, and comparison commands.
  Follow the canonical setup and one-time manual domain registration steps in
  [Start local Cadence and register the domain](../../README.md#start-local-cadence-and-register-the-domain).

## Setup and offline tests

From `recipes/incident-triage/python/bare`:

```bash
./run.sh setup
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python durability_manifest.py
.venv/bin/python check_clean_copy.py
```

The tests and line-manifest check are offline.

## Run through the generic recipe interface

Terminal 1:

```bash
./run.sh worker --mode mock
```

Terminal 2:

```bash
./run.sh start --mode mock
```

`mock` keeps the scripted planner. `live` calls a catalog model from the plan
and revise Activities. For the keynote and ContribFest model path, select
`qwen2.5-local` explicitly and pull `qwen2.5:7b` before the event. Ollama must be
running at `http://localhost:11434`. The generic Worker still defaults to
`llama3.2-local` when `INCIDENT_TRIAGE_MODEL_ID` is unset. Set
`INCIDENT_TRIAGE_MODEL_ID` on the Worker to select another catalog model. With
Ollama, each request carries a JSON schema that allows only the fixture's
services and bounded text. It also requires a lookup before the first draft,
skips services already looked up, and blocks drafting while an ERROR line
names a service nobody has looked at. The model still chooses which service to
check next. Each model activity
prints one `SPEND` line: reported input and output tokens, a running total, and
an external API charge of $0. Local compute is unpriced. A missing token count
stays unavailable.

```bash
ollama pull qwen2.5:7b
INCIDENT_TRIAGE_MODEL_ID=qwen2.5-local ./run.sh worker --mode live
# In a second terminal:
./run.sh start --mode live
```

The comparison command stays on the scripted planner and prints the raw asyncio
column beside local Cadence.

The Workflow waits first for a `guidance` Signal and later for an `approval`
Signal. `explorer.yaml` exposes guidance, revision, and approval controls in the
Local Samples Explorer.

## What you'll see

These screenshots come from mock runs against local Cadence and Cadence Web.
`./run.sh start --mode mock` prints Workflow ID `incident-triage-demo`. The
Explorer uses `incident-triage-python-bare-mock-demo` for that same mock
selection, and **Resolve latest run** follows the Explorer ID. Open the Run
for the path you started.

**1. The agent goes the wrong way.** On the Run's **Queries** tab, run
`status`. The scripted planner checked inventory twice. The Workflow's guard
blocked the repeat, and the draft blames inventory. The phase is
`AWAITING_GUIDANCE`: the Workflow is waiting for a person, and no Worker is busy.

![status Query while the Workflow waits for guidance](docs/images/2-awaiting-guidance.png)

**2. Send guidance.** From the repository root, run `./scripts/explore.sh`,
choose Incident Triage and mock mode. If you started the Worker and Run from
the commands the Explorer shows, send the Signal there. Enter the fields,
select **Send Add guidance**, then **Confirm Add guidance**. Try this guidance:
`Payments deployed v2.14 at 10:02. Check payments.`

![Local Samples Explorer Signal controls for Incident Triage](docs/images/3-explorer-signals.png)

The approval control in this screenshot is now labeled **Approval decision**.

You can send the same Signal from the Cadence CLI. Use the Workflow ID from
the path you started:

```bash
cadence --domain cadence-ai-samples workflow signal -w <workflow-id> \
  -n guidance -i '"Payments deployed v2.14 at 10:02. Check payments."'
```

**3. The agent follows the evidence.** Run `status` again. The guidance is
recorded, the new lookups follow checkout, payments, and ledger, and the draft
names the ledger connection pool. The setup lookups weren't run again. The phase
is `AWAITING_APPROVAL`.

![status Query after guidance, waiting for approval](docs/images/4-awaiting-approval.png)

**4. Approve.** Send `approve` from the Explorer, or run the CLI with the same
Workflow ID:

```bash
cadence --domain cadence-ai-samples workflow signal -w <workflow-id> \
  -n approval -i '"approve"'
```

The **Summary** tab shows the Run completed, with one keyed conclusion and its
receipt.

![Completed Run with the approved conclusion](docs/images/5-completed.png)

**5. A temporary failure retries by itself.** The durability rehearsal below
starts its own Run and makes the first gateway log lookup return HTTP 429.
Find that Workflow ID as `workflow_id` in `.evidence/rehearsal/manifest.json`,
or open the newest `incident-triage-…` Run in the domain's Workflow list. In
that Run's **History**, the Activity shows `1 Retry` and then completes. The
Activity's retry policy did this; the agent code has no retry loop.

![History with the gateway log lookup retried once after a 429](docs/images/1-retry-429.png)

## Retry-policy exercise

[`python/bare/exercises/retry_policy_live`](python/bare/exercises/retry_policy_live/README.md)
runs this Workflow with a real model and prints each Cadence Web link. It adds
a temporary 429, a permanent 404, an injected repeated call, and a revise and
guidance pass. The one edit is the gateway lookup's retry policy.

## Run the durability rehearsal

```bash
.venv/bin/python run_rehearsal.py --evidence .evidence/rehearsal
```

The self-checking rehearsal injects one HTTP 429, bounds the tool loop, changes
the brief, corrects the wrong answer with guidance, kills every Worker during
the approval wait, restarts Workers, and approves the conclusion. It fails
unless setup Activities remain recorded, no Activity runs during the
zero-worker interval, the final answer is correct, and one keyed write occurs.

Run the five bounded endings:

```bash
.venv/bin/python run_variants.py --evidence .evidence/variants.json
```

They cover approval expiration, rejection, a nonretryable graph 404, planning
budget exhaustion, and a committed write whose first reply is lost.

## Compare raw asyncio with Cadence

```bash
.venv/bin/python run_compare.py
.venv/bin/python verify_comparisons.py --count 3
```

The command runs raw first and then the local Cadence rehearsal. It prints one
human-readable table and writes a machine-readable record under
`.evidence/compare-runs/`. The checked-in
[`evidence/comparison-baseline.json`](evidence/comparison-baseline.json) is a
summarized baseline from three runs. It keeps the command, runtime, and
deterministic counters. It does not keep per-run ledgers or process output.

Both paths use six planner steps and a repeated-call limit of two. Expected
deterministic counters for this fault schedule are:

- observed scripted model calls: raw 16, Cadence 11;
- repeated tool calls: raw 14, Cadence 3;
- completed setup steps redone after interruption: raw 8, Cadence 0;
- upload attempts: one on each path;
- observed final writes: one committed write on each path;
- duplicate uploads: zero on each path.

Wall time is measured, retained, and expected to vary. Local Cadence is slower
in the current short scripted harness because orchestration overhead dominates
subsecond synthetic work. The table says so. No fixed per-call multiplier is
reported as tokens or cost. The useful provenance is the observed `plan_next`
and `revise_draft` ledger entries.

## Fairness and line counts

The raw baseline has the same step limit and repeated-call guard as the Cadence
workflow, plus bounded retry with backoff, exception handling, an in-process
changed-brief task, in-memory state, process-local write deduplication, and a
live approval wait. It is not deliberately weakened.

`durability-lines.json` classifies retry, state, and deduplication lines in
`raw_agent.py` and `workflow.py` using the same rules. Every entry includes its
file, line range, category, and rationale; the validator rejects overlaps,
comments, blank lines, invalid ranges, and paths outside the recipe. These
counts describe handwritten orchestration plumbing, not total code size or SDK
internals. They are evidence, not a promise that every Cadence example has fewer
source lines.

## Workflow ID reuse

`start` uses `incident-triage-demo` with `ALLOW_DUPLICATE`. A new Run may reuse
the ID after the previous Run closes. Cadence rejects a duplicate while a Run is
open, and the CLI reports that condition. Use another `--workflow-id` when you
want concurrent runs. Stored input and the conclusion receipt include the Run
ID, so the new Run does not read the earlier Run's rows.

## Copying the recipe

Copy the complete `recipes/incident-triage` directory. The implementation does
not import another recipe or repository-only runtime code. Keep nondeterministic
work and side effects in Activities, preserve the idempotency key on the final
write, and replace the synthetic fixtures only with data safe for your
application.

If the launcher cannot prepare the environment, run:

```bash
python3.13 -m venv .venv
.venv/bin/python -m pip install -e .
```

## Recorded keynote source

The [keynote source snapshot](python/bare/keynote/README.md) preserves the runtime,
recording controller and synthetic evidence behind the five presentation clips.
Cite the public export as [PR #162](https://github.com/cadence-workflow/cadence-ai-samples/pull/162).
It is separate from this reusable recipe and from the recommended agent install
path. Scripted demo setup (injected 429, capture-only duplicate, automated
Signals, presentation holds, controlled Worker kill) is labeled separately from
Cadence behavior (retry scheduling, Signal delivery, replay, completion). The
[playback guide](python/bare/keynote/PLAYBACK.md) explains the whole agent first,
then failed lookup, incomplete diagnosis, guidance, and same-Run recovery, with
checkpoints and seek times verified against the current clips. The current
constrained planner can follow the error path directly, and its outputs and
counters can differ. Offline verifiers cover frozen receipts and checkpoint
references.
