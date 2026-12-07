# Concept 01: Isolated OpenAI Agents run in a Docker Sandbox

Run an OpenAI Agents SDK agent inside an isolated Docker Sandbox microVM managed
by a single Cadence Activity:

- **Host:** Cadence Workflow and Worker (`workflow.py`, `activity.py`)
- **Sandbox microVM:** OpenAI Agents SDK greeting script (`sandbox/sandbox_agent.py`, tracing disabled)
- **Model:** Local Ollama (`qwen2.5:0.5b`) on the host, allowed via a sandbox-scoped network rule

## Prerequisites

- Python 3.12 or 3.13 on the host.
- A local Cadence server at `localhost:7833` (using the built-in `default`
  domain), plus Cadence Web at <http://localhost:8088>. Follow
  [Start local Cadence](../../README.md#start-local-cadence).
- Docker Desktop (or another compatible Docker builder) to build and export the
  local agent image.
- Docker Sandboxes (`sbx`) installed and signed in (`sbx login`), with the
  one-time global network policy manually initialized to `deny-all` on a fresh
  installation:
  ```bash
  sbx policy init deny-all
  ```

  This sample never initializes, resets, or changes global `sbx` policy. If your
  machine already has a different global policy (such as `balanced` or
  `allow-all`), do not reset or overwrite it for this sample; global allow rules
  are inherited by local sandboxes and will broaden the effective policy beyond
  Ollama.
- [Ollama](https://ollama.com/) running on the host (`localhost:11434`) with
  `qwen2.5:0.5b` pulled. Start the Ollama app (or run
  `brew services start ollama` on macOS / `ollama serve` in another terminal),
  then pull and verify the model:
  ```bash
  ollama pull qwen2.5:0.5b
  ollama run qwen2.5:0.5b "Say ok."
  ```

## How It Works

The Cadence Worker and Workflow stay on the host. There is no Cadence Worker
inside the microVM and no `cadence.contrib.openai` wrapping.

In [`activity.py`](activity.py), one enclosing Activity (`concept.run_isolated_agent`)
uses direct `sbx` CLI calls to create a mountless microVM, allow only the host
Ollama chat-completions request for that sandbox, execute
[`sandbox/sandbox_agent.py`](sandbox/sandbox_agent.py), and remove the microVM in `finally`:

```python
@activity.defn(name=RUN_ISOLATED_AGENT_ACTIVITY)
async def run_isolated_agent(prompt: str) -> str:
    sandbox_name = f"cadence-concept-01-{uuid.uuid4().hex[:8]}"
    created = False
    try:
        await _run_sbx(
            "create",
            "--name", sandbox_name,
            "--template", SANDBOX_IMAGE,
            "--pull", "never",
            "--skills", "off",
            "--static-mcp", "none",
            "--no-progress",
            "shell",
        )
        created = True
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
        greeting = output.strip()
        if not greeting:
            raise RuntimeError("Sandbox agent returned an empty greeting.")
        return greeting
    finally:
        if created:
            try:
                await _run_sbx("rm", "--force", sandbox_name)
            except RuntimeError as cleanup_error:
                logger.warning(
                    "Sandbox cleanup failed for %s: %s",
                    sandbox_name,
                    cleanup_error,
                )
```

How this Activity runs:

| Area | What happens | Not covered |
| --- | --- | --- |
| **Runtime** | Docker Desktop builds and exports [`sandbox/Dockerfile`](sandbox/Dockerfile); `sbx` boots it in an isolated microVM with its own Linux kernel. | Running inside a host Docker container. |
| **Isolation** | Mountless, no host skills or MCP, tracing off, and only `POST localhost:11434/v1/chat/completions` allowed via `host.docker.internal`. | Proof against sandbox escapes. |
| **Retries & opacity** | Cadence records only the enclosing Activity input/result. No retry policy is configured in this minimal sample; when retries are enabled, each retry boots a fresh microVM and reruns the whole call. | Resuming internal agent turns. |
| **Cleanup** | `try`/`finally` removes the microVM on normal exit or ordinary failure. | Host Worker-crash recovery. |

## Running the Sample

From `concepts/agent-isolation/01-openai-agents/`:

1. Build the local agent image from `./sandbox` and import it into `sbx`:

   ```bash
   docker build -t cadence-concept-agent-isolation-01:local ./sandbox
   docker image save cadence-concept-agent-isolation-01:local \
     -o /tmp/cadence-concept-agent-isolation-01.tar
   sbx --no-input template load /tmp/cadence-concept-agent-isolation-01.tar
   rm -f /tmp/cadence-concept-agent-isolation-01.tar
   sbx --no-input template ls
   ```

   **Troubleshooting TLS-inspecting proxies:** If `pip install` inside
   `docker build` fails certificate verification behind a TLS-inspecting proxy,
   pass your proxy CA bundle as a build-time BuildKit secret instead of the
   plain `docker build` line above:

   ```bash
   docker build --secret id=pip_cert,src=/path/to/proxy-ca.pem \
     -t cadence-concept-agent-isolation-01:local ./sandbox
   ```

   No certificate is committed or baked into the built image, and runtime
   sandbox isolation is unchanged.

2. Create the host Python virtual environment and install the host package:

   ```bash
   python3.13 -m venv .venv
   .venv/bin/python -m pip install -e .
   ```

3. Start the host Worker in terminal 1 and leave it running:

   ```bash
   .venv/bin/python worker.py
   ```

4. In terminal 2 (from the same directory), start one Workflow run:

   ```bash
   .venv/bin/python start.py
   ```

   `start.py` prints `workflow_id` and `run_id` and exits.

5. Observe the run in Cadence Web at <http://localhost:8088> (domain
   `default`):
   - **Completed Workflow result:** a nonempty greeting generated by `qwen2.5:0.5b`.
   - **History tab:** one enclosing `concept.run_isolated_agent` Activity, with
     no separate internal model-turn Activities.

6. Confirm the microVM was removed after completion:

   ```bash
   sbx --no-input ls
   ```

7. To inspect the effective isolation policy directly (without modifying global
   policy), create and inspect a sandbox with the same commands used in
   [`activity.py`](activity.py), then remove it:

   ```bash
   sbx --no-input create --name cadence-concept-01-check \
     --template cadence-concept-agent-isolation-01:local --pull never \
     --skills off --static-mcp none --no-progress shell
   sbx --no-input policy allow network --sandbox cadence-concept-01-check \
     --method POST --path /v1/chat/completions localhost:11434
   sbx --no-input inspect cadence-concept-01-check
   sbx --no-input policy ls --sandbox cadence-concept-01-check
   sbx --no-input policy check http --sandbox cadence-concept-01-check \
     --method POST http://localhost:11434/v1/chat/completions
   sbx --no-input policy check http --sandbox cadence-concept-01-check \
     --method GET http://localhost:11434/api/tags
   sbx --no-input policy check network --sandbox cadence-concept-01-check \
     api.openai.com:443
   sbx --no-input rm --force cadence-concept-01-check
   ```

   Expected results with a `deny-all` global baseline:
   - **Allowed:** `POST http://localhost:11434/v1/chat/completions`
   - **Denied:** `GET http://localhost:11434/api/tags` and `api.openai.com:443`

## References

Source files grouped by where they run:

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
- [Ollama](https://ollama.com/)
