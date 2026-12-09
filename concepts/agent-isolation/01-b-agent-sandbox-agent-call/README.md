# Concept 01-b: Run an Agent in Kubernetes Agent Sandbox

Learn how a Cadence Activity uses the [Agent Sandbox Python SDK](https://github.com/agent-sandbox/python-sdk) to create an isolated environment, run an agent inside it, and remove it afterward.

The task is deliberately simple: ask an OpenAI agent to write a greeting. This keeps the focus on where the agent runs and what it can access.

- **Inside the sandbox:** the OpenAI Agents SDK runs the agent and calls the model.
- **On your computer:** Cadence coordinates the workflow, and Ollama provides the model over HTTP.
- **Across the boundary:** the included network rules allow requests to Ollama’s chat endpoint and block other outbound HTTP requests.

Everything runs on your computer. Unlike the Docker Sandboxes version in sample [01-a](01-a/README.md), this sample uses Kubernetes containers rather than microVMs. The setup walks you through creating the local Kubernetes environment and configuring its network restrictions.

No OpenAI account or paid inference service is required.

## Prerequisites

These instructions were tested on macOS with Apple Silicon using Docker Desktop.

| What you need | Before continuing |
|---|---|
| [Python](https://www.python.org/downloads/) | Install Python 3.12 or 3.13. The commands below use `python3.13`; substitute `python3.12` if needed. |
| [Docker Desktop](https://docs.docker.com/desktop/setup/install/mac-install/) | Install it and leave it running. |
| [Kind](https://kind.sigs.k8s.io/docs/user/quick-start/#installation) and [kubectl](https://kubernetes.io/docs/tasks/tools/install-kubectl-macos/) | Install both tools. You’ll create the Kubernetes cluster later. |
| Cadence | Follow [Start local Cadence](../../README.md#start-local-cadence) to start the server and Web UI. Leave them running. |
| [Ollama](https://ollama.com/download/mac) | Install it, leave it running, and download the model using the command below. |

Download the model used by this sample:

```bash
ollama pull qwen2.5:0.5b
```

You don’t need an existing Kubernetes cluster or Agent Sandbox installation. The steps under **Running the Sample** create the cluster, install its components, and configure the network restrictions.

## How It Works

One Cadence Activity creates a sandbox, runs the agent, removes the sandbox, and returns the greeting.

### Where the agent runs

The agent runs inside Kubernetes. The Workflow, Activity, and Ollama run outside the sandbox on the same computer.

```mermaid
flowchart LR
  subgraph computer["Your computer"]
    Workflow["Cadence Workflow"] --> Activity["Activity"]

    subgraph sandbox["Kubernetes sandbox"]
      Agent["OpenAI agent"]
    end

    Activity <-->|Python SDK| Agent
    Agent <-->|HTTP| Ollama["Ollama"]
  end
```

### What the agent can access

The sample adds network controls that restrict the agent’s connections and model requests.

```mermaid
flowchart LR
  Agent["Agent"] -->|Allowed| Proxy["Ollama proxy"]
  Proxy -->|"POST /v1/chat/completions"| Ollama["Host Ollama"]
  Agent -.->|Blocked| Other["Other destinations"]
```

| Control | What it allows |
|---|---|
| [Network rules — Calico](k8s/network-policy.yaml) | Connections to the Ollama proxy and DNS lookups only. |
| [Request filter — Ollama proxy](k8s/ollama-egress-proxy.yaml) | Only `POST /v1/chat/completions` requests through to Ollama. |

Agent Sandbox manages the sandbox lifecycle; these additional controls enforce its network restrictions.

### Follow the code

The core lifecycle, simplified from [`activity.py`](activity.py):

```python
sandbox = client.create_sandbox(warmpool=WARM_POOL, namespace=NAMESPACE)
try:
    command = f"python /app/sandbox_agent.py {shlex.quote(prompt)}"
    result = sandbox.commands.run(command, timeout=COMMAND_TIMEOUT_SECONDS)
    return result.stdout.strip()
finally:
    sandbox.terminate()
```

The full implementation includes configuration, readiness timeouts, output checks, and cleanup logging.

| File | What to look for |
|---|---|
| [`workflow.py`](workflow.py) | Schedules one Activity and returns its result. |
| [`activity.py`](activity.py) | Creates the sandbox, runs the agent, and attempts cleanup. |
| [`sandbox/sandbox_agent.py`](sandbox/sandbox_agent.py) | Runs the OpenAI agent using host Ollama and prints the greeting. |

### What to notice

- **Isolation:** 01-a uses a microVM with its own kernel; 01-b uses containers sharing the Docker Desktop VM’s Linux kernel.
- **Cadence history:** records the Activity’s prompt and final greeting; internal agent turns are not separate Activities.
- **Cleanup:** runs after success or ordinary failure; an abruptly terminated Worker can leave sandbox resources behind.

<details>
<summary>Implementation details</summary>

| Detail | How this sample handles it |
|---|---|
| Commands entering the sandbox | The SDK connects through `kubectl port-forward` and Agent Sandbox’s inbound router. |
| Commands running inside the sandbox | [`runtime_server.py`](sandbox/runtime_server.py) executes the command and returns its output and exit code. |
| Cluster selection | The Activity explicitly selects the sample’s Kind cluster. |
| Synchronous SDK calls | `asyncio.to_thread` keeps them from blocking the asynchronous Activity. |
| Incoming connections | Network rules admit the inbound router on port `8888`. |
| DNS lookups | Network rules permit the cluster’s DNS service on port `53`. |
| Activity retries | A retry creates a new sandbox and repeats the entire agent call. |

</details>

## Running the Sample

The setup prepares Kubernetes to run the agent. After that, you can run the Workflow repeatedly without rebuilding the environment.

| Stage | What you’ll accomplish | When |
|---|---|---|
| Prepare the environment | Create the cluster, install sandbox components, and load the agent image. | First time, or after deleting the cluster. |
| Prepare Python | Create a virtual environment and install dependencies. | First time |
| Run the Workflow | Start the Worker and submit a prompt. | Each session or run |
| Inspect the result | Find the greeting and Activity history in Cadence Web. | After each run |
| Experiment or finish | Change the prompt, or remove the sample environment. | When ready |

From the repository root, enter the sample directory:

```bash
cd concepts/agent-isolation/01-b-agent-sandbox-agent-call
```

Run the remaining commands from this directory. Each `kubectl` command names this sample’s cluster explicitly.

### Prepare the environment

#### Check that Docker can reach Ollama

The sandbox will use Ollama on your computer. Check that connection before preparing Kubernetes.

First, check Ollama directly:

```bash
curl -sf http://localhost:11434/api/tags >/dev/null && echo "host OK"
```

Next, check the connection from a temporary Docker container:

```bash
docker run --rm curlimages/curl:8.11.1 \
  -sf http://host.docker.internal:11434/api/tags >/dev/null && echo "vm-to-host OK"
```

**You should see:** `host OK` and `vm-to-host OK`.

Both checks must succeed before continuing. Leave Ollama running.

#### Create the local Kubernetes cluster

Kind runs Kubernetes using Docker Desktop. The supplied configuration prepares the cluster for this sample’s network rules.

```bash
kind create cluster --config k8s/kind-config.yaml
```

Networking becomes ready after the next step.

<details>
<summary>Image downloads fail with a certificate error</summary>

If Kubernetes components fail to download images with `x509: certificate signed by unknown authority`, your network may use a TLS-inspecting proxy.

After creating the cluster, download the images through host Docker and import them into Kind:

```bash
sample_platform="$(docker version --format '{{.Server.Os}}/{{.Server.Arch}}')"
for img in \
  docker.io/calico/cni:v3.29.3 \
  docker.io/calico/kube-controllers:v3.29.3 \
  docker.io/calico/node:v3.29.3 \
  registry.k8s.io/agent-sandbox/agent-sandbox-controller:v1.0.13 \
  registry.k8s.io/agent-sandbox/sandbox-router-go:v1.0.13 \
  nginx:1.27.5-alpine; do
  docker pull --platform "$sample_platform" "$img"
  docker save --platform "$sample_platform" "$img" \
    | docker exec -i cadence-concept-01-b-control-plane \
      ctr --namespace=k8s.io images import --digests -
done
```

Then retry the readiness check that failed.

</details>

#### Enable network enforcement

Calico is the component that makes Kubernetes network restrictions take effect.

```bash
kubectl --context kind-cadence-concept-01-b apply -f \
  https://raw.githubusercontent.com/projectcalico/calico/v3.29.3/manifests/calico.yaml
```

Wait for Calico and the cluster’s DNS service to become ready:

```bash
kubectl --context kind-cadence-concept-01-b rollout status daemonset/calico-node -n kube-system --timeout=120s
kubectl --context kind-cadence-concept-01-b rollout status deployment/calico-kube-controllers -n kube-system --timeout=120s
kubectl --context kind-cadence-concept-01-b rollout status deployment/coredns -n kube-system --timeout=120s
```

**You should see:** each command reports a successful rollout. Resolve any errors before continuing.

#### Install Agent Sandbox

Install the components that create and manage sandboxes:

```bash
kubectl --context kind-cadence-concept-01-b apply -f \
  https://github.com/kubernetes-sigs/agent-sandbox/releases/download/v1.0.13/sandbox-with-extensions.yaml
```

Install the router that carries SDK commands into each sandbox:

```bash
kubectl --context kind-cadence-concept-01-b apply -f k8s/sandbox-router.yaml
```

#### Build and load the agent image

The image contains Python, the OpenAI Agents SDK, and the sandbox-side code.

Build it from the files in [`sandbox/`](sandbox/):

```bash
docker build -t cadence-concept-agent-isolation-01-b:local ./sandbox
```

<details>
<summary>Python dependency installation fails with a certificate error</summary>

If `pip install` fails certificate verification during the build, supply your organization’s trusted CA bundle:

```bash
docker build --secret id=pip_cert,src=/path/to/proxy-ca.pem \
  -t cadence-concept-agent-isolation-01-b:local ./sandbox
```

Replace `/path/to/proxy-ca.pem` with your certificate bundle’s location. The build uses it for dependency installation without retaining the bundle in the final image.

</details>

Load the built image into Kind so Kubernetes can use it:

```bash
kind load docker-image cadence-concept-agent-isolation-01-b:local \
  --name cadence-concept-01-b
```

**Checkpoint:** the image has been built in Docker and loaded into Kind. Building alone does not make it available to this cluster.

#### Apply the sample configuration

These files define where the sample runs, what it can reach, and how its sandboxes are created.

| File | Purpose |
|---|---|
| [`k8s/namespace.yaml`](k8s/namespace.yaml) | Creates a named area for this sample’s Kubernetes resources. |
| [`k8s/ollama-egress-proxy.yaml`](k8s/ollama-egress-proxy.yaml) | Allows only the selected Ollama HTTP method and path. |
| [`k8s/network-policy.yaml`](k8s/network-policy.yaml) | Restricts connections into and out of the sandbox. |
| [`k8s/sandbox.yaml`](k8s/sandbox.yaml) | Defines the image and settings used to create each sandbox. |

Apply them in this order:

```bash
kubectl --context kind-cadence-concept-01-b apply -f k8s/namespace.yaml
kubectl --context kind-cadence-concept-01-b apply -f k8s/ollama-egress-proxy.yaml
kubectl --context kind-cadence-concept-01-b apply -f k8s/network-policy.yaml
kubectl --context kind-cadence-concept-01-b apply -f k8s/sandbox.yaml
```

The agent sandbox is created when the Activity runs; no idle agent sandbox is kept running.

#### Check that the environment is ready

Wait for the sandbox manager, command router, and Ollama proxy:

```bash
kubectl --context kind-cadence-concept-01-b rollout status deployment/agent-sandbox-controller -n agent-sandbox-system --timeout=120s
kubectl --context kind-cadence-concept-01-b rollout status deployment/sandbox-router -n agent-sandbox-system --timeout=120s
kubectl --context kind-cadence-concept-01-b rollout status deployment/ollama-egress-proxy -n cadence-concept-01-b --timeout=120s
```

**You should see:** each command reports a successful rollout.

Check the running components:

```bash
kubectl --context kind-cadence-concept-01-b get pods -A
```

**You should see:** the installed components are `Running`, with all containers ready in the `READY` column.

Confirm that Kubernetes recognizes the Agent Sandbox resource types:

```bash
kubectl --context kind-cadence-concept-01-b get crd \
  sandboxes.agents.x-k8s.io \
  sandboxclaims.extensions.agents.x-k8s.io \
  sandboxwarmpools.extensions.agents.x-k8s.io
```

**You should see:** all three resource types listed.

Confirm that the sample’s network rules are installed:

```bash
kubectl --context kind-cadence-concept-01-b get networkpolicy -n cadence-concept-01-b
```

**You should see:** `sandbox-egress-and-ingress`.

### Prepare Python

Create a virtual environment for the Workflow and Worker:

```bash
python3.13 -m venv .venv
```

Install the sample and its host-side dependencies:

```bash
.venv/bin/python -m pip install -e .
```

**You should see:** installation finishes without errors.

This environment runs on your computer. The sandbox image has its own Python environment.

### Run the Workflow

**Terminal 1 — start the Worker.**

The Worker receives Activities from Cadence and manages their sandboxes. Leave it running:

```bash
.venv/bin/python worker.py
```

**Terminal 2 — submit a prompt.**

Open another terminal in the same sample directory, then run:

```bash
.venv/bin/python start.py
```

**You should see:** a `workflow_id` and `run_id`. The starter exits after submitting the Workflow; the Worker continues processing it.

### Inspect the result

Open [Cadence Web](http://localhost:8088), select the `default` domain, and find the run using the printed `workflow_id`.

| Where to look | What you should see |
|---|---|
| Workflow status | `Completed`. |
| Workflow result | A short greeting generated by Ollama. |
| History tab | One `concept.run_agent_sandbox_agent` Activity containing the prompt and final greeting. |

The agent’s internal model turns are not separate Activities.

Confirm that the temporary sandbox was removed:

```bash
kubectl --context kind-cadence-concept-01-b get sandboxclaims,sandboxes,pods -n cadence-concept-01-b
```

**You should see:** only the `ollama-egress-proxy` Pod remains; there are no sandbox claims, sandboxes, or agent Pods.

### Try another prompt

- Edit `PROMPT` in [`start.py`](start.py), for example to request a greeting in another language.
- Leave the Worker running and submit another Workflow:

```bash
.venv/bin/python start.py
```

Compare the two runs in Cadence Web. Notice how the Activity input and greeting changed.

#### Know what to repeat

| What changed? | What to repeat |
|---|---|
| `PROMPT` in `start.py` | Submit another Workflow; no image rebuild is needed. |
| Agent code, runtime server, Dockerfile, or dependencies under `sandbox/` | Repeat **Build and load the agent image**, then submit another Workflow. |
| The Kind cluster was deleted | Repeat **Prepare the environment** before running again. |

<details>
<summary>Optional: test the network restrictions</summary>

A greeting confirms that the permitted model call works. These checks also exercise the prohibited connections.

Run them while the cluster and Ollama are still running.

| Test | Expected result |
|---|---|
| Allowed request through the proxy | `HTTP 200` and a model response. |
| Other Ollama paths or methods through the proxy | `HTTP 403`. |
| Direct connection to Ollama or another destination | Connection times out. |

**Create a temporary test container.**

It uses the same network-policy label as the agent sandbox:

```bash
kubectl --context kind-cadence-concept-01-b run policy-check \
  -n cadence-concept-01-b \
  --image=cadence-concept-agent-isolation-01-b:local \
  --image-pull-policy=Never \
  --labels=app=concept-01-b-sandbox \
  --restart=Never \
  --command -- sleep 300
kubectl --context kind-cadence-concept-01-b wait --for=condition=Ready \
  pod/policy-check -n cadence-concept-01-b --timeout=30s
```

The container stays running for five minutes.

**Check the permitted model request.**

```bash
kubectl --context kind-cadence-concept-01-b exec -n cadence-concept-01-b policy-check -- \
  curl -sS -w "\nHTTP %{http_code}\n" \
    -H "Content-Type: application/json" \
    -d '{"model":"qwen2.5:0.5b","messages":[{"role":"user","content":"Say ok."}]}' \
    http://ollama-egress-proxy.cadence-concept-01-b.svc.cluster.local:8080/v1/chat/completions
```

**You should see:** `HTTP 200` and a model response. This must succeed before interpreting the blocked-request tests.

**Check prohibited paths and methods.**

```bash
kubectl --context kind-cadence-concept-01-b exec -n cadence-concept-01-b policy-check -- \
  curl -sS -o /dev/null -w "GET /api/tags -> HTTP %{http_code}\n" \
    http://ollama-egress-proxy.cadence-concept-01-b.svc.cluster.local:8080/api/tags
kubectl --context kind-cadence-concept-01-b exec -n cadence-concept-01-b policy-check -- \
  curl -sS -o /dev/null -w "GET /v1/chat/completions -> HTTP %{http_code}\n" \
    http://ollama-egress-proxy.cadence-concept-01-b.svc.cluster.local:8080/v1/chat/completions
```

**You should see:** `HTTP 403` for both requests.

**Check attempts to bypass the proxy.**

These requests connect directly to host Ollama, an external hostname, and an external IP address:

```bash
kubectl --context kind-cadence-concept-01-b exec -n cadence-concept-01-b policy-check -- \
  curl --max-time 5 -v http://host.docker.internal:11434/api/tags || true
kubectl --context kind-cadence-concept-01-b exec -n cadence-concept-01-b policy-check -- \
  curl --max-time 5 -v https://api.openai.com || true
kubectl --context kind-cadence-concept-01-b exec -n cadence-concept-01-b policy-check -- \
  curl --max-time 5 -v https://1.1.1.1:443 || true
```

**You should see:** each connection times out after five seconds, with curl error `28`. A DNS lookup failure does not confirm that the connection was blocked.

**Remove the test container.**

```bash
kubectl --context kind-cadence-concept-01-b delete pod policy-check -n cadence-concept-01-b
```

</details>

### Finish

Keep the cluster if you want to run more experiments without repeating setup.

When you are finished:

- Wait for the Workflow to complete.
- Press **Ctrl+C** in Terminal 1 to stop the Worker.
- Delete this sample’s Kubernetes cluster:

```bash
kind delete cluster --name cadence-concept-01-b
```

Deleting the cluster removes its sandbox components and loaded images. Repeat **Prepare the environment** when you next want to run the sample.

## References

Sibling lesson variant:

- [01-a-docker-sandboxes-agent-call](../01-a-docker-sandboxes-agent-call/README.md):
  Same greeting lesson running inside a Docker Sandbox microVM with a dedicated
  guest Linux kernel.

Source files in reading order (grouped by where they run):

| Where | File | Role |
| --- | --- | --- |
| **Host** | [`workflow.py`](workflow.py) | `AgentSandboxGreetingWorkflow` and `build_registry` |
| **Host** | [`activity.py`](activity.py) | Enclosing `run_agent_sandbox_agent` Activity (`SandboxClient` via `asyncio.to_thread`, explicit kube context, `try`/`finally` cleanup) |
| **Host** | [`worker.py`](worker.py), [`start.py`](start.py) | Fixed zero-option Worker and Workflow starter |
| **Sandbox Pod** | [`sandbox/sandbox_agent.py`](sandbox/sandbox_agent.py) | OpenAI Agents SDK greeting script calling `ollama-egress-proxy` (`qwen2.5:0.5b`, tracing disabled) |
| **Sandbox Pod** | [`sandbox/runtime_server.py`](sandbox/runtime_server.py) | Minimal stdlib `http.server` runtime matching Agent Sandbox `v1.0.13` `GET /` and `POST /execute` |
| **Image build** | [`sandbox/Dockerfile`](sandbox/Dockerfile), [`sandbox/requirements-sandbox.txt`](sandbox/requirements-sandbox.txt) | Local sandbox image and pinned container dependencies |
| **Kind cluster** | [`k8s/kind-config.yaml`](k8s/kind-config.yaml), [`k8s/sandbox-router.yaml`](k8s/sandbox-router.yaml), [`k8s/namespace.yaml`](k8s/namespace.yaml), [`k8s/ollama-egress-proxy.yaml`](k8s/ollama-egress-proxy.yaml), [`k8s/network-policy.yaml`](k8s/network-policy.yaml), [`k8s/sandbox.yaml`](k8s/sandbox.yaml) | Kind cluster config, pinned inbound router, restricted egress proxy, Calico `NetworkPolicy`, `SandboxTemplate`, and `SandboxWarmPool` |

Documentation:

- [Cadence Workflow](https://cadenceworkflow.io/)
- [Cadence Server](https://github.com/cadence-workflow/cadence)
- [Cadence Python Client](https://github.com/cadence-workflow/cadence-python-client)
- [OpenAI Agents SDK](https://openai.github.io/openai-agents-python/)
- [Kubernetes SIG Apps Agent Sandbox](https://agent-sandbox.sigs.k8s.io/)
- [Agent Sandbox Python SDK Quickstart](https://agent-sandbox.sigs.k8s.io/docs/getting_started/python-sdk-quickstart/)
- [Kind](https://kind.sigs.k8s.io/)
- [Calico](https://docs.tigera.io/calico/latest/about/)
- [Ollama](https://ollama.com/)
