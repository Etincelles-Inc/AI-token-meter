# LM Studio integration

## Microsoft Store edition

1. Start the local LM Studio server and load a model. Make sure the matching LM Studio CLI (lms) is available in the same user profile.
2. Open Etincelles Token Meter with **Engine** set to **Auto**. Approve **Automatic setup** to allow the native prediction event subscription. **Connection details** shows the status.
3. Send a prompt in your normal client. After the response, check **Write**. A single output token has no decode interval. **Read** stays unavailable because the native event lacks isolated prefill timing.

The Store edition uses the [LM Studio event stream](https://lmstudio.ai/docs/cli/serve/log-stream) on the detected local port. Keep the existing client address. If the subscription ends, check that the server and its CLI use the same user profile and that the server permits local access.

## Portable edition and source checkout

1. Start LM Studio's local server (default base URL `http://127.0.0.1:1234`). The desktop app and its standalone llmster core use the same native API. Keep the server bound to loopback for a local connection.
2. Open the candidate widget's **Engine / model** settings. Select `lmstudio`, set that base URL, and leave Model blank for the latest captured model or enter the exact request model identifier.
3. Choose **Copy capture URL**. The default is `http://127.0.0.1:18630`. Set your API client's base URL to this capture URL, retaining its native API path.
4. Send an ordinary request through `/api/v1/chat`, or the older `/api/v0/chat/completions` or `/api/v0/completions` paths. Use native v1 for JSON or SSE streaming timing. Use non-streaming JSON for v0 timing.
5. At completion, **Write** shows the native `stats.tokens_per_second` value. Open **Options > Connection capabilities** to see what the current connection actually reported.

Use the engine root as the upstream URL; do not append `/v1` there. The proxy forwards paths without rewriting them. If the server requires authentication, forward your client's bearer token, or set an environment variable and enter its name in the widget's **Auth environment variable** setting. Do not store tokens in URLs or source files.

For a source checkout, `python -m token_speedometer --backend lmstudio --upstream http://127.0.0.1:1234` opens the widget. Add `--check-connection` for a read-only reachability report; a model catalogue alone cannot verify inference timing. Model discovery includes native v1 model keys and loaded instance identifiers, or v0 LLM/VLM IDs. It does not download or load models.

## Measurement limits

- Write uses the generation rate reported by LM Studio, without recomputing it from packet arrival times, output text or token counts.
- The documented native API provides time to first token, but no isolated engine prefill duration. **Read remains unavailable.** TTFT can include other work and is not substituted for prefill time.
- Native v1 statistics arrive with the final JSON result or the streaming `chat.end` result. The tested v0 streaming endpoints omitted generation speed, so those requests are forwarded with timing unavailable; use v1 streaming or v0 non-streaming JSON for a Write reading. Intermediate text packets and prompt-progress events do not become speed readings. This adapter does not claim continuous live decode timing.
- Read stays unavailable during idle. An available Write dial resets to zero after five idle seconds and wakes on a new measurement.
- Requests sent directly to the engine, including the LM Studio desktop chat, bypass the widget's capture proxy and are not measured by this adapter.
- OpenAI-compatible `/v1/...` and Anthropic-compatible endpoints can be forwarded, but timing is unavailable when the response omits native statistics. A compatible request format alone does not imply timing support.
- This is an API integration; it does not prove every model, runtime, engine version, GPU or operating system has been tested. See [validation](VALIDATION.md).

## Disconnect or remove

Restore your client's original LM Studio base URL before closing or uninstalling the widget. The widget uninstaller does not remove LM Studio, its models or its settings. No engine plug-in is installed by this adapter.

## Primary references

- [Native chat response fields](https://lmstudio.ai/docs/developer/rest/chat)
- [Native streaming events](https://lmstudio.ai/docs/developer/rest/streaming-events)
- [Native model discovery](https://lmstudio.ai/docs/developer/rest/list)
- [Older v0 endpoints](https://lmstudio.ai/docs/developer/rest/endpoints)
- [LM Studio headless core](https://lmstudio.ai/docs/developer/core/headless)
