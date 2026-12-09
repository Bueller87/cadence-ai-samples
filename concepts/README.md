# Concepts

Concepts is an experimental teaching track made up of very small, numbered,
independently runnable examples. Each topic starts at a hello-world level and
introduces one idea at a time, prioritizing readability over configurability.

For fuller, scenario-oriented workflow samples, browse
[Recipes](../README.md#run-a-recipe) or use the Local Samples Explorer
described in the [project README](../README.md#explore-the-samples).
Contributors authoring or updating Concept examples should follow
[SPEC.md](SPEC.md).

## Start local Cadence

Examples that run against Cadence use a local Cadence server and its built-in
`default` domain, which stock local Cadence creates automatically on startup (no
manual domain registration required).

From a separate clone of
[cadence-workflow/cadence](https://github.com/cadence-workflow/cadence):

```bash
docker compose -f docker/docker-compose.yml up -d
```

Cadence Web is normally available at <http://localhost:8088>. Individual
example READMEs link back to this section or list any additional prerequisites
they need.

## Examples

This table of contents lists only checked-in Concept examples.

### Agent tool calls

- [01-scripted-openai-agents](agent-tool-calls/01-scripted-openai-agents/README.md):
  Minimal OpenAI Agents tool-calling loop on Cadence Python using a
  deterministic `Model` adapter and one synthetic lookup Activity.

### Agent isolation

- [01-a-docker-sandboxes-agent-call](agent-isolation/01-a-docker-sandboxes-agent-call/README.md):
  Minimal OpenAI Agents SDK greeting running inside a Docker Sandbox microVM
  managed by one host Cadence Activity against local Ollama (`qwen2.5:0.5b`).
- [01-b-agent-sandbox-agent-call](agent-isolation/01-b-agent-sandbox-agent-call/README.md):
  Minimal OpenAI Agents SDK greeting running inside a Kubernetes Agent Sandbox
  Pod on local Kind managed by one host Cadence Activity (`k8s-agent-sandbox`)
  with Calico `NetworkPolicy` and `ollama-egress-proxy` against local Ollama
  (`qwen2.5:0.5b`).

When an approved example is added, removed, renamed, or moved, update this
table of contents and any affected neighboring example README links in the same
change (see [SPEC.md](SPEC.md)).
