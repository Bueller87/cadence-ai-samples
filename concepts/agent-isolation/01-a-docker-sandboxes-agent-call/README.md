# Concept 01-a: Isolated OpenAI Agents run in a Docker Sandbox

**What you will learn:** how to run an OpenAI Agents SDK agent inside a fresh
Docker Sandbox microVM managed by one host Cadence Activity, with local Ollama
providing model inference outside the sandbox.

- **Framework and model:** OpenAI Agents SDK is the agent framework and local
  Ollama (`qwen2.5:0.5b`) provides inference. No OpenAI account or real OpenAI
  API key is required.
- **Host:** Cadence Workflow and Worker (`workflow.py`, `activity.py`) and
  Ollama (`localhost:11434`).
- **Sandbox microVM:** OpenAI Agents SDK greeting script
  (`sandbox/sandbox_agent.py`, tracing disabled).

## Prerequisites

- **Validated platform:** macOS with Apple Silicon.
- Python 3.12 or 3.13 on the host.
- A local Cadence server at `localhost:7833` (using the built-in `default`
  domain), plus Cadence Web at <http://localhost:8088>. Follow
  [Start local Cadence](../../README.md#start-local-cadence).
- Docker Desktop (or another compatible Docker builder) to build and export the
  local agent image.
- Docker Sandboxes (`sbx`) installed (see the
  [Docker Sandboxes get started guide](https://docs.docker.com/ai/sandboxes/get-started/))
  and signed in (`sbx login`).
- On a fresh `sbx` installation, initialize the one-time global network policy
  to `deny-all` so sandboxes start with no inherited outbound allowances:

  ```bash
  sbx policy init deny-all
  ```

  This sample never initializes, resets, or changes global `sbx` policy. If your
  machine already has a different global policy (such as `balanced` or
  `allow-all`), do not reset or overwrite it for this sample. Sandbox policies
  inherit global allow rules, so any claim of Ollama-only network access in this
  sample depends on the `deny-all` global baseline.
- [Ollama](https://ollama.com/) running on the host (`localhost:11434`). Start
  the Ollama app (or run `brew services start ollama` on macOS / `ollama serve`
  in another terminal), then pull the model used by `sandbox/sandbox_agent.py`:

  ```bash
  ollama pull qwen2.5:0.5b
  ```

  Verify that Ollama can serve the model locally. You should see a short reply
  such as `ok` printed to your terminal:

  ```bash
  ollama run qwen2.5:0.5b "Say ok."
  ```

## How It Works

```mermaid
flowchart TB
  Cadence["Cadence"]

  subgraph host [Host]
    Workflow["Workflow"]
    Activity["Host Activity<br/>Create, run, clean up"]
    subgraph microVM [Docker Sandbox microVM]
      Agent["OpenAI agent"]
    end
    Ollama["Ollama"]
  end

  Workflow --> Cadence
  Cadence --> Activity
  Activity --> Agent
  Agent -->|"HTTP"| Ollama
```

**Image, builder, and microVM roles:** Docker Desktop (or another compatible
Docker builder) builds [`sandbox/Dockerfile`](sandbox/Dockerfile) into a local
Docker image that packages Python, dependencies, and
[`sandbox/sandbox_agent.py`](sandbox/sandbox_agent.py). You build and import
that image into `sbx` once during preparation (not during each Activity run).
At runtime, `sbx` boots the imported template inside a fresh Docker Sandbox
microVM with its own separate Linux guest kernel. Neither a Cadence Worker nor
Ollama runs inside the microVM.

**Reading order:** [`workflow.py`](workflow.py) -> [`activity.py`](activity.py) -> [`sandbox/sandbox_agent.py`](sandbox/sandbox_agent.py).

In [`activity.py`](activity.py), one enclosing Activity
(`concept.run_isolated_agent`) runs the entire microVM lifecycle using direct
`sbx` CLI calls: creating the microVM, adding the sandbox-scoped network rule,
running the agent, and removing the microVM in `finally`. These are steps inside
one Activity, not separate Cadence Activities.

Excerpt from `run_isolated_agent` in [`activity.py`](activity.py) showing the
sandbox-scoped Ollama rule and agent execution:

```python
# Allow only the host Ollama chat-completions endpoint for this sandbox.
await _run_sbx(
    "policy", "allow", "network",
    "--sandbox", sandbox_name,
    "--method", "POST",
    "--path", OLLAMA_CHAT_PATH,
    OLLAMA_HOST,
)

output = await _run_sbx(
    "exec", "--no-progress", sandbox_name,
    "python", "/app/sandbox_agent.py", prompt,
)
```

See [`activity.py`](activity.py) for the complete implementation, including
microVM creation, empty-output validation, and `try`/`finally` cleanup.

**Isolation settings:**

| Setting | Purpose |
| --- | --- |
| Mountless `sbx create` (no workspace path) | Prevents host directories from being mounted into the microVM. |
| `--template cadence-concept-agent-isolation-01:local --pull never` | Boots only the locally imported sandbox template without pulling from a registry. |
| `--skills off` | Disables shared host agent skills inside the microVM. |
| `--static-mcp none` | Disables static host MCP server configuration inside the microVM. |
| `policy allow network --sandbox ... --method POST --path /v1/chat/completions localhost:11434` | Allows only the host Ollama chat-completions endpoint for this microVM (effective Ollama-only isolation depends on the `deny-all` global baseline because sandbox policies inherit global allow rules). |
| `OPENAI_AGENTS_DISABLE_TRACING=1` and `tracing_disabled=True` | Disables OpenAI Agents SDK trace exports from inside the microVM. |

**Why two Ollama addresses appear:** The host `sbx` policy rule targets
`localhost:11434` because Ollama listens on the host loopback interface. Inside
the microVM, `localhost` refers to the guest VM itself, so
[`sandbox/sandbox_agent.py`](sandbox/sandbox_agent.py) connects to
`http://host.docker.internal:11434/v1` to reach the host Ollama server through
the sandbox network proxy.

**Output path and Cadence history:** `sandbox/sandbox_agent.py` prints its final
greeting to stdout. `sbx exec` exposes that stdout to the host Activity,
`run_isolated_agent` returns the stripped string, and Cadence records it as the
Activity result. Cadence records the enclosing Activity's prompt input and final
result in Workflow history; internal agent turns are opaque to Cadence, and
microVM isolation does not keep Activity payloads out of Cadence history.

**Cleanup and retry limitations:**

- `try`/`finally` removes the microVM on normal exit or ordinary failure, but it
  does not cover a host Worker crash.
- No retry policy is configured in this minimal sample. When retries are
  enabled, each retry boots a fresh microVM and reruns the entire agent call;
  Cadence cannot resume internal agent turns.
- MicroVM isolation and network policy reduce blast radius, but this sample is
  not a proof against sandbox escapes.

## Running the Sample

Run all commands below from `concepts/agent-isolation/01-a-docker-sandboxes-agent-call/`.

### Prepare the sandbox image

Image preparation is separate from running the Workflow. Whenever you edit
[`sandbox/sandbox_agent.py`](sandbox/sandbox_agent.py),
[`sandbox/Dockerfile`](sandbox/Dockerfile), or
[`sandbox/requirements-sandbox.txt`](sandbox/requirements-sandbox.txt), repeat
`docker build` -> `docker image save` -> `sbx template load`; until you repeat
those steps, new microVMs continue using the previously imported version.
Changing `PROMPT` in [`start.py`](start.py) does not require rebuilding or
reimporting the image.

1. Build the local Docker image from `./sandbox`:

   ```bash
   docker build -t cadence-concept-agent-isolation-01:local ./sandbox
   ```

   <details>
   <summary>Troubleshooting TLS-inspecting proxies during docker build</summary>

   If `pip install` inside `docker build` fails certificate verification behind
   a TLS-inspecting proxy, pass your proxy CA bundle as a build-time BuildKit
   secret instead of the plain `docker build` command above:

   ```bash
   docker build --secret id=pip_cert,src=/path/to/proxy-ca.pem \
     -t cadence-concept-agent-isolation-01:local ./sandbox
   ```

   No certificate is committed or baked into the built image, and runtime
   sandbox isolation is unchanged.

   </details>

2. Export the built image to a temporary `.tar` archive:

   ```bash
   docker image save cadence-concept-agent-isolation-01:local \
     -o /tmp/cadence-concept-agent-isolation-01.tar
   ```

3. Import the `.tar` archive into the separate `sbx` template store:

   ```bash
   sbx --no-input template load /tmp/cadence-concept-agent-isolation-01.tar
   ```

4. Delete the temporary `.tar` archive (the imported template remains in `sbx`):

   ```bash
   rm -f /tmp/cadence-concept-agent-isolation-01.tar
   ```

5. List the `sbx` templates to confirm the import. You should see
   `cadence-concept-agent-isolation-01:local` in the output:

   ```bash
   sbx --no-input template ls
   ```

### Run the Workflow

1. Create a host Python virtual environment for the sample:

   ```bash
   python3.13 -m venv .venv
   ```

2. Install the host sample package and its dependencies into the virtual
   environment:

   ```bash
   .venv/bin/python -m pip install -e .
   ```

3. Start the host Cadence Worker in terminal 1 and leave it running:

   ```bash
   .venv/bin/python worker.py
   ```

4. In terminal 2 (from the same directory), start one Workflow run. `start.py`
   prints `workflow_id=...` and `run_id=...` and exits:

   ```bash
   .venv/bin/python start.py
   ```

5. Open Cadence Web at <http://localhost:8088>, select the `default` domain, and
   open the run matching the printed `workflow_id` and `run_id`:
   - **Completed Workflow result:** a nonempty greeting generated by
     `qwen2.5:0.5b`.
   - **History tab:** one enclosing `concept.run_isolated_agent` Activity with
     its prompt input and greeting result, and no separate internal model-turn
     Activities.

6. List running sandboxes to confirm the sample microVM was removed after
   completion. No `cadence-concept-01-*` sandbox should remain listed:

   ```bash
   sbx --no-input ls
   ```

### Try a small exercise

Edit `PROMPT` in [`start.py`](start.py) (for example, ask for a greeting in a
different language), rerun `.venv/bin/python start.py` without rebuilding the
Docker image, and compare the recorded Activity input and result for both runs
in Cadence Web.

<details>
<summary>Optional: inspect the sandbox network policy (7 steps)</summary>

These commands inspect the effective policy on a temporary microVM without
modifying your global `sbx` policy. `sbx policy check` evaluates the configured
policy rules; it does not send a request from the isolated agent and is not a
sandbox escape test. Do not reset or overwrite an existing global policy.

1. Create a temporary inspection microVM using the same settings as
   [`activity.py`](activity.py):

   ```bash
   sbx --no-input create --name cadence-concept-01-check \
     --template cadence-concept-agent-isolation-01:local --pull never \
     --skills off --static-mcp none --no-progress shell
   ```

2. Add the sandbox-specific Ollama chat-completions allowance:

   ```bash
   sbx --no-input policy allow network --sandbox cadence-concept-01-check \
     --method POST --path /v1/chat/completions localhost:11434
   ```

3. Inspect the microVM configuration. You should see the template, name, and
   mountless configuration details for `cadence-concept-01-check`:

   ```bash
   sbx --no-input inspect cadence-concept-01-check
   ```

4. Inspect the effective policy, including any inherited global rules. You
   should see the sandbox-scoped `POST localhost:11434/v1/chat/completions`
   rule alongside any inherited global rules:

   ```bash
   sbx --no-input policy ls --sandbox cadence-concept-01-check
   ```

5. Check that the chat-completions request is permitted. The check should
   report that the request is allowed:

   ```bash
   sbx --no-input policy check http --sandbox cadence-concept-01-check \
     --method POST http://localhost:11434/v1/chat/completions
   ```

6. Check that another Ollama endpoint and an external destination are denied
   when using the required `deny-all` global baseline. Under `deny-all`, both
   checks should report denied:

   ```bash
   sbx --no-input policy check http --sandbox cadence-concept-01-check \
     --method GET http://localhost:11434/api/tags
   sbx --no-input policy check network --sandbox cadence-concept-01-check \
     api.openai.com:443
   ```

7. Remove the temporary inspection microVM:

   ```bash
   sbx --no-input rm --force cadence-concept-01-check
   ```

</details>

## References

Sibling lesson variant:

- [01-b-agent-sandbox-agent-call](../01-b-agent-sandbox-agent-call/README.md):
  Same greeting lesson running inside a Kubernetes Agent Sandbox Pod on local
  Kind (shared Linux VM kernel) with Calico `NetworkPolicy` and
  `ollama-egress-proxy`.

Source files in reading order (grouped by where they run):

| Where | File | Role |
| --- | --- | --- |
| **Host** | [`workflow.py`](workflow.py) | `IsolatedGreetingWorkflow` and `build_registry` |
| **Host** | [`activity.py`](activity.py) | Enclosing `run_isolated_agent` Activity (`sbx` create, policy, exec, `try`/`finally` cleanup) |
| **Host** | [`worker.py`](worker.py), [`start.py`](start.py) | Fixed zero-option Worker and Workflow starter |
| **Sandbox microVM** | [`sandbox/sandbox_agent.py`](sandbox/sandbox_agent.py) | OpenAI Agents SDK greeting script calling host Ollama (`qwen2.5:0.5b`, tracing disabled) |
| **Image build** | [`sandbox/Dockerfile`](sandbox/Dockerfile), [`sandbox/requirements-sandbox.txt`](sandbox/requirements-sandbox.txt) | Local sandbox image and pinned container dependencies |

Documentation:

- [Cadence Workflow](https://cadenceworkflow.io/)
- [Cadence Server](https://github.com/cadence-workflow/cadence)
- [Cadence Python Client](https://github.com/cadence-workflow/cadence-python-client)
- [OpenAI Agents SDK](https://openai.github.io/openai-agents-python/)
- [Docker Sandboxes](https://docs.docker.com/ai/sandboxes/)
- [Docker Sandboxes get started](https://docs.docker.com/ai/sandboxes/get-started/)
- [Ollama](https://ollama.com/)
