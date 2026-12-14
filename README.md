# ple-harness: a robust engineering agent for gpt-oss-120b on Vertex AI

An agent harness for the *Physical-Engineering's Last Exam* (PLE) benchmark, built on the
competition's `custom-openai` sample and paired with `google-cloud/gpt-oss-120b`. It talks to the
model through the OpenAI Chat Completions API (`MODEL_BASE_URL`, `MODEL_API_KEY`, `MODEL_NAME`).

## What this harness adds to the sample

gpt-oss-120b served on Vertex AI does not reliably return its tool calls in `tool_calls`. In our
dev runs most turns of a long task lost the call: it arrived as harmony-format text
(`<|channel|>commentary to=functions.bash<|message|>{...}`), as a bare script, or (most often) at
the very end of the hidden reasoning channel, leaving a turn with no content and no call. The
sample's loop reads such a turn as "finished" and ends the task after one or two steps. This
harness turns those turns back into work:

| Mechanism | What it does |
|---|---|
| Leaked-call recovery (`leaked_call`, `reasoning_call`) | Parses a call from harmony text or from the tail of the reasoning (JSON arguments, a one-line command, or a here-document script), infers the tool from the argument names when no function is named, un-escapes double-escaped scripts, and runs it as a real call. Prose and echoed tool output are rejected. |
| Bounded retries | An unreadable leak gets a corrective prompt; only *consecutive* unreadable leaks count toward the limit. |
| Deliverable guard | Before accepting a final answer, checks that the deliverable path named in the task exists and is non-empty (`test -s`), and sends the agent back otherwise. |
| Self-review rounds | An agent that declares itself done with more than 35% of its time left, after real work, is asked to review its work in focused rounds (up to 20, cycling through the focus areas): format and schema conformance against the templates, sources of every value, independent calculation checks, the constraint register, completeness and cost, then a fresh-eyes pass; each round ends with fixing and re-running its script. |
| Stall handling | A turn with no tool call early in the run gets a short "continue" prompt; the run ends only after 6 such turns in a row. |
| Document reading | `read_file` returns the text of PDF, xlsx/xlsm, docx, pptx and DXF files (extracted inside the task container with whatever libraries it has, with XML and `pdftotext` fallbacks), instead of raw bytes. |
| Engineering working rules | The system prompt asks for a checklist of exact names and formats, use of the governing revision with a record of resolved conflicts, one re-runnable calculation script, a complete first version early, and verification against worked examples. |
| Time cap | `MAX_TASK_MINUTES` bounds each task's working time (cost control); the sample's deadline handling still asks for the final summary before it. |

Everything below this point describes the sample's machinery, which this harness keeps.

| File | Purpose |
|---|---|
| `serve.py` | Entry point: serves `harness.solve` on `$PORT` |
| `harness.py` | Agent loop, container and MCP tools, context compaction, and deadline management |
| `taskbridge.py` | Serve protocol implementation (shared across Python samples) |
| `requirements.txt` | Pinned `openai` and `websockets` dependencies |
| `symbols.py` | Symbol counter (template matching over 4 rotations) placed in the task container when the model reads a raster drawing |
| `submission.yaml` | Model declaration, build command, and server startup command |

## How it works

### Tools and MCP discovery
The model gets four core tools that execute inside the task container: `bash`,
`read_file`, `write_file` (with `append` support for large files), and
`edit_file` (exact string replacement).

When a task provides MCP servers (documents, spreadsheets, email, CAD, etc.),
small catalogs (up to 128 total tools and under 40,000 characters of schema
JSON) are exposed directly as function tools. When the catalog is larger, the
prompt lists the available MCP servers and provides `mcp_find` and `mcp_call`
tools so the model can search and invoke them on demand without bloating every
prompt.

### GPT-6 on the Responses API
In a local run on `openai/<model>`, OpenAI's GPT-6 models (such as
`gpt-6-astra`) reject requests that combine function tools with
`reasoning_effort` on `/v1/chat/completions`, so `harness.py` calls them through
the Responses API at `max` effort (and automatically falls back to the Responses
API if any other model returns that `400`). The harness keeps its internal
message history in Chat Completions format and converts it on each call, passing
`store: false` and round-tripping output items (including encrypted reasoning
items) across turns. All other models, including `local-model`, use Chat
Completions.

### Streaming and deadline handling
Every model call is streamed. Tool calls execute and return results along with
the remaining time from `limits.agent_timeout_sec`. If a response is truncated
at the token limit or empty, the harness prompts the model to continue and
stitches truncated replies together.

`harness.py` caps every `bash` command's timeout so it ends before the wrap-up
window. Three minutes before the task deadline, it interrupts any in-flight
stream and asks the model for its final summary. If time runs out before the summary finishes,
whatever text has streamed so far is sent as `final_message`.

### Retries and context compaction
Assistant messages preserve provider-specific fields (such as Gemini thought
signatures and Claude signed thinking blocks), and Claude calls mark the system
prompt and newest message with `cache_control` for prompt caching. Timeouts,
`429` rate limits, `5xx` errors, dropped connections, mid-stream errors, and
streams that end without a finish reason are retried up to five times with
backoff (`RETRY_WAITS`, 5 seconds to 2 minutes, stopping before the wrap-up
window) without adding failed partial responses to the conversation. If an
endpoint rejects `max_completion_tokens`, the harness falls back to `max_tokens`
or lowers the requested limit automatically.

To keep long runs within the context window, large tool outputs are head/tail
truncated immediately. Once the prompt exceeds `COMPACT_AT_TOKENS` (or if the
endpoint returns a context-length error), the harness first trims older tool
outputs that the model has already seen. If the conversation is still too large,
it asks the model to summarize older turns into concise notes while preserving
Claude's signed thinking blocks on the recent turns kept in history.

## Configuring the model

```yaml
model_api: google-cloud/gpt-oss-120b
```

A `google-cloud/<id>` entry contains no API key; the harness reads the key from
environment variables. To switch models, set `model_api` to another
`google-cloud/<id>` model. For a local run on your own OpenAI key, set
`model_api: openai/<model>` and put `OPENAI_API_KEY` in your environment or
`--env-file`; such an entry is not accepted for submission
([`docs/models.md`](../../docs/models.md#your-own-model-local-runs-only)).

Optional settings under `env:` in `submission.yaml`:

| Variable | Default | Description |
|---|---|---|
| `MAX_OUTPUT_TOKENS` | `32000` | Max completion tokens per call (lowered automatically if the endpoint enforces a smaller cap). For GPT 6 Astra in a local run, whose reasoning counts toward it, set its maximum, `128000` |
| `COMPACT_AT_TOKENS` | `150000` | Prompt token threshold that triggers context compaction (this sample sets `90000` for gpt-oss's 131,072-token window; raise it when you switch to a model with a larger one) |
| `REASONING_EFFORT` | the model's highest | Reasoning level sent with each call: `max` for Claude, GLM, GPT-6 and DeepSeek-V4, `high` for the others |
| `MAX_TASK_MINUTES` | none (the task's limit) | Caps the agent's working time per task; `submission.yaml` sets `45` |
| `MAX_REVIEWS` | `20` | Self-review rounds requested when the agent finishes early |

## Debugging on your host

To run `serve.py` directly on your host outside Docker:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
MODEL_BASE_URL=http://localhost:4000/v1 MODEL_API_KEY=$MODEL_PROXY_KEY MODEL_NAME=gpt-oss-120b PORT=8765 \
    .venv/bin/python serve.py
```

Then connect `eval/run.py` to it from the competition repository:

```bash
uv run python eval/run.py --url ws://127.0.0.1:8765 --name custom-openai --tasks data-center-site-model
```
