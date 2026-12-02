# Human In The Loop

This is the recommended introductory example for `cadence-ai-samples`. Follow
the steps below to run a compact offline mock workflow that requires no AI
provider credentials, then inspect where the Workflow calls the model, pauses
durably for human approval, and resumes.

## 1. What you will build and observe

A ride-booking agent can prepare a trip, but a human must authorize the
simulated booking. The approval pause must survive Worker restarts without
repeating completed model work or executing the tool after rejection.

The Workflow owns pending call IDs and decisions. It waits durably for
`approve_tool_call` or `reject_tool_call`, then either runs the synthetic booking
Activity or resumes the agent with a rejection. Mock and live use the same
Workflow; only the Worker differs. A mock Worker answers model requests from a
small fake model ([`mock_model.py`](python/openai-agents/mock_model.py)) without
reading catalogs or contacting a provider.

## 2. Prerequisites

- Python 3.12 or 3.13.
- A local Cadence server at `localhost:7833` with the `cadence-ai-samples`
  domain registered. Follow the canonical setup and one-time manual domain
  registration steps in
  [Start local Cadence and register the domain](../../README.md#start-local-cadence-and-register-the-domain).
- Live mode only: a compatible entry in repository-root
  [`models.yaml`](../../models.yaml). Mock mode needs no AI provider credentials.

The dependency pins use Cadence Python client commit
`2bc1af4207d20cd99ae64fa1ef82d803905af947`, OpenAI Agents `0.12.5`, OpenAI
`2.30.0`, Pydantic `2.12.5`, and PyYAML `6.0.2`.

## 3. Setup and offline mock walkthrough

From the repository root, prepare the Python environment:

```bash
cd recipes/human-in-the-loop/python/openai-agents
./run.sh setup
```

If your default package index requires unavailable credentials, use the public
index for this public project:

```bash
PIP_INDEX_URL=https://pypi.org/simple .venv/bin/python -m pip install -e .
```

Start one mock Worker and keep it running:

```bash
./run.sh worker --mode mock
```

In another terminal (in `recipes/human-in-the-loop/python/openai-agents`), start
an approval run and inspect the pending interruption:

```bash
./run.sh --workflow-id ride-approve start --mode mock \
  --text "Book a ride from 123 Market Street to 1 Ferry Building."
./run.sh --workflow-id ride-approve status
```

`status` prints the `get_interruptions` markdown: the pending tool call, its
arguments, and its call ID. The mock call ID is always `mock-ride-1`. Approve
it:

```bash
./run.sh --workflow-id ride-approve approve --call-id mock-ride-1
```

Repeat with a different Workflow ID to exercise rejection:

```bash
./run.sh --workflow-id ride-reject start --mode mock
./run.sh --workflow-id ride-reject status
./run.sh --workflow-id ride-reject reject --call-id mock-ride-1
```

## 4. Expected approval and rejection results

- **Approve Run (`ride-approve`):** Executes the synthetic
  `human-in-the-loop.book-ride` Activity and returns
  `"The simulated ride booking completed."`.
- **Reject Run (`ride-reject`):** Returns
  `"The simulated ride request was rejected."` and never schedules the booking
  Activity.

Check the result in Cadence Web (`http://localhost:8088`) or the Workflow
history. The mock Worker does not read `models.yaml`, inspect credentials, or
contact an AI provider.

`start --mode` only declares the Worker mode you expect and is not sent to the
Workflow; the running Worker decides mock or live. Run one Worker per task list
at a time, and match `--mode` to it. A `start --mode live` against a mock Worker
runs the mock without warning.

Cadence Web can run the `get_interruptions` query. Its markdown result includes
buttons for the same approve and reject Signals.

## 5. Where it happens in the Workflow

Read [`python/openai-agents/workflow.py`](python/openai-agents/workflow.py) to
see the full orchestration in one file:

- **Model calls:** `HumanInTheLoopWorkflow.run` executes `Runner.run(...)` in
  Workflow code. Cadence's OpenAI Agents adapter turns each model request into
  the `OpenAIActivities.invoke_model` Activity on the Worker. When the model
  requests `book_ride` (registered with `needs_approval=True`), `Runner.run`
  returns an interruption instead of executing the tool.
- **Durable approval wait:** The Workflow records pending tool calls in
  `self._pending` (exposed via the `get_interruptions` Query) and pauses on
  `await workflow.wait_condition(...)` until every pending `call_id` has a
  decision delivered by the `approve_tool_call` or `reject_tool_call` Signal.
- **Resumption:** Once signaled, the Workflow rebuilds the agent state with
  `result.to_state()`, applies `state.approve(item)` or `state.reject(item, ...)`,
  and loops back into `Runner.run`. Approval schedules the
  `human-in-the-loop.book-ride` Activity (`book_ride`); rejection feeds the
  rejection message back to the model without calling `book_ride`.

## Restart and Workflow ID behavior

While `status` shows the pending call, stop the Worker with Ctrl-C. Start a
replacement Worker with the same mode, domain, and task list. The status command
returns the same pending call from history, and the replacement Worker processes
the eventual decision. Completed Activities are not called again during replay.

Runs use a 24-hour Workflow execution timeout but no application approval timer.
If that timeout closes a pending Run, start a new Run and obtain a new call ID.

The default ID is `human-in-the-loop-openai-agents-demo` with `ALLOW_DUPLICATE`.
It can be reused after a Run closes. An open duplicate is rejected; wait for it
to close or pass a different `--workflow-id`.

Next step: once you have seen a durable approval wait and Worker restart here,
continue to [Incident Triage](../incident-triage/README.md) to observe multi-step
recovery after Worker interruption and compare Cadence with plain asyncio.

## Architecture

`request → model Activity → Workflow wait → human Signal → booking or rejection`

OpenAI Agents runs its control loop in Workflow code. Cadence's OpenAI adapter
turns each model request into `OpenAIActivities.invoke_model`;
`human-in-the-loop.book-ride` is a separate Activity. The Worker resolves the
Workflow's logical model name: a live Worker to its selected `models.yaml`
entry, a mock Worker to the fake model. Provider, model, endpoint, and
credentials never enter Workflow input or query output.

## Explorer approval and rejection

The optional recipe-root [`explorer.yaml`](explorer.yaml) declares
`approve_tool_call` and `reject_tool_call` for the Local Samples Explorer. After
starting a Run, use **Open queries** or `./run.sh status` to obtain the
pending `call_id`. Resolve the exact current Run in the Explorer, enter that ID
in the rendered field, choose approve or reject, and complete the separate
confirmation step. The Explorer sends the value as the Signal handler's one
positional string argument.

The call ID is submitted in a same-origin POST body. It is not added to Explorer
URLs, logs, saved browser state, durable validation evidence, or sanitized error
text. Cadence-Web acceptance still does not prove the Workflow processed the
decision; confirm the resulting Run result or history.

## Reliability and failures

Unknown and stale call IDs are ignored. The first valid decision wins, including
conflicting duplicate Signals. Rejection never executes the booking Activity.
The synthetic Activity demonstrates orchestration, not exactly-once external
side effects; a real booking API would need its own idempotency key.

Unsafe endpoints, missing remote credentials, invalid booking arguments, and
unsupported providers fail clearly. Provider errors are sanitized
before entering Workflow history.

## Local Ollama live walkthrough

Install and start Ollama, then make sure the catalog model is available:

```bash
ollama pull llama3.2:latest
curl -fsS http://localhost:11434/api/tags
```

Start the live Worker. No API key is used for local Ollama:

```bash
./run.sh worker --mode live --confirm-live \
  --model-id llama3.2-local
```

Start, inspect, and decide a live Run from another terminal:

```bash
./run.sh --workflow-id ride-live start --mode live \
  --text "Book a ride from 123 Market Street to 1 Ferry Building for one passenger."
./run.sh --workflow-id ride-live status
./run.sh --workflow-id ride-live approve --call-id CALL_ID_FROM_STATUS
```

## Other catalog models

Live mode accepts every compatible Google, Ollama, or OpenAI entry in
repository-root `models.yaml`; the recipe has no model-ID allowlist. Google and
OpenAI entries require `MODEL_AI_KEY` and an HTTPS endpoint. Ollama entries
require a loopback endpoint and no key.

```bash
export MODEL_AI_KEY="replace-with-your-key"
./run.sh worker --mode live --confirm-live \
  --model-id gemini-flash-lite
```

Live providers may incur cost. Never put a secret in `models.yaml`, command
arguments, Workflow input, or source control. The start and decision commands
intentionally have no model, endpoint, or credential options.

## Tests

From `recipes/human-in-the-loop/python/openai-agents`:

```bash
.venv/bin/python -m unittest discover -s tests -v
python tests/local_cadence_checks.py
```

The unittest suite is offline. The second command requires local Cadence and
checks both decisions, duplicate/stale behavior, Worker replacement, and history
counts. Repository-level generator and Explorer suites also cover recipe
independence and command discovery.

## Copying this recipe

Copy the entire `recipes/human-in-the-loop` directory and retain the
`models.yaml` catalog convention. Do not import templates or another recipe.
Keep provider calls and tools at Activity boundaries, and replace the synthetic
booking with a real integration only after adding an idempotency key, secret
handling, retry policy, and explicit authorization controls.

Retain `explorer.yaml` only if the copied Workflow keeps the exact approve and
reject Signal names, one positional string `call_id`, and the same confirmation
semantics. Modify and test the declaration with any handler change, or remove it
to keep the copied recipe runnable without Explorer Signal controls. The file
must not contain commands, Workflow IDs, model or provider configuration,
endpoints, credentials, query results, or raw JSON templates.

## Manual setup recovery

If the launcher cannot prepare the implementation, run:

```bash
python3.13 -m venv .venv
.venv/bin/python -m pip install -e .
```
