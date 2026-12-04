# Concepts

Concepts is an experimental teaching track made up of very small, numbered,
independently runnable examples. Each topic starts at a hello-world level and
introduces one idea at a time, prioritizing readability over configurability.

For fuller, scenario-oriented workflow samples, browse
[Recipes](../README.md#run-a-recipe) or use the Local Samples Explorer
described in the [project README](../README.md#explore-the-samples).
Contributors authoring or updating Concept examples should follow
[SPEC.md](SPEC.md).

## Start local Cadence and register the domain

Examples that run against Cadence use a local Cadence server and the
`cadence-ai-samples` domain. A fresh local server does not create that domain
automatically, and this repository does not automate domain registration; run
it once manually after starting Cadence.

From a separate clone of
[cadence-workflow/cadence](https://github.com/cadence-workflow/cadence):

```bash
docker compose -f docker/docker-compose.yml up -d
cadence --domain cadence-ai-samples domain register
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

- [01-openai-agents](agent-isolation/01-openai-agents/README.md):
  Minimal OpenAI Agents SDK greeting running inside a Docker Sandbox microVM
  managed by one host Cadence Activity against local Ollama (`llama3.2`).

When an approved example is added, removed, renamed, or moved, update this
table of contents and any affected neighboring example README links in the same
change (see [SPEC.md](SPEC.md)).
