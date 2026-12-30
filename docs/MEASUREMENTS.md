# Native timing and adapter contract

Polling refreshes the display. It is never the denominator used to calculate a native speed.

## vLLM

Fresh Read = delta request_prefill_kv_computed_tokens_sum / delta request_prefill_time_seconds_sum, using matched request histogram counts. Cached prompt tokens are excluded by that engine field. If these metrics are missing, Read stays unavailable.

Completed Write = (delta request_generation_tokens_sum - delta request_generation_tokens_count) / delta request_decode_time_seconds_sum. Subtracting request count excludes one first output token per request. This matches a first-to-last output-token interval.

Live Write = (delta generation_tokens_total - delta time_to_first_token_seconds_count) / delta inter_token_latency_seconds_sum while requests are active. The inter-token interval count is only a consistency gate, never a substitute for token count. Speculative packets may contain multiple tokens.

Counters reset safely. Inconsistent histogram counts wait for a coherent scrape. Initial cumulative observations are labeled Run average; subsequent completions are labeled Last prefill/decode or a cohort size. Multiple engines/requests are weighted by summed engine time, not by the arithmetic mean of speeds.

The vLLM design defines phases and scheduling semantics. Queue/network delay is not treated as prefill compute. Server preemption/scheduling behavior within native phase timings follows the installed engine version.

Primary sources:
- [vLLM metrics](https://docs.vllm.ai/en/latest/usage/metrics/)
- [vLLM metrics design](https://github.com/vllm-project/vllm/blob/main/docs/design/metrics.md)
- [NVIDIA benchmark metric definitions](https://docs.nvidia.com/nim/benchmarking/llm/metrics)

## Ollama

The Windows Store feed copies the rates printed by the native Ollama runner. Its generation timer covers the intervals between successive output tokens. A one-token reply clears the current Write reading and leaves session history unchanged.

Some [llama.cpp runners](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/server-context.cpp#L786-L803) report a recent generation rate (`tg_3s`) starting at 100 generated tokens and no more frequently than every three seconds. A slow token can stretch that interval. The native widget shows each reported interval as live Write until final timing arrives. Read waits for actual prompt timing. Short replies and other runner versions may provide final timings only. Only completed phase rates enter graphs, peaks and averages.

The portable capture path follows [Ollama's API rate calculations](https://github.com/ollama/ollama/blob/v0.40.22/api/types.go#L1122-L1145).

- Read = (prompt_eval_count - prompt_eval_cached_count) / (prompt_eval_duration / 1e9). Older responses without a cache count use the reported prompt count. No new prompt tokens or an invalid cache count leaves Read awaiting timing.
- Write = eval_count / (eval_duration / 1e9) for two or more output tokens. With fewer tokens there is no measurable interval. The API counts the first token, so on the tested runner the API rate is 128/127 times the log rate for 128 outputs and twice the log rate for two outputs.

Only the final native response supplies these fields; native streaming replies update the meter when done is true. Capture supports both NDJSON streams and ordinary JSON. OpenAI-compatible usage counts do not imply that native timing exists.

Primary sources:
- [Ollama generate](https://docs.ollama.com/api/generate)
- [Ollama chat](https://docs.ollama.com/api/chat)

## llama.cpp

Read shows **Batch prefill**. The meter uses the server's "llamacpp:prompt_tokens_seconds" rate when prompt tokens advance. Otherwise it can divide the change in "prompt_tokens_total" by the change in "prompt_seconds_total". The batch timer starts at decode submission. Request-level prompt timing can include additional work, so the rates can differ, especially on short prompts.

Write shows **Native decode** when the server reports "llamacpp:predicted_tokens_seconds" and the generation counter advances. In [llama.cpp b11249](https://github.com/ggml-org/llama.cpp/blob/b11249/tools/server/server-context.cpp#L3653-L3735) the engine counts the intervals after the first generated token of each completion. A single-token response has no generation interval. Several completions between polls produce one time-weighted reading. A zero or missing rate on a known gauge server leaves Write awaiting timing and adds no history point. Another monitor can consume the current rates by reading /metrics.

The first poll or a counter reset establishes a baseline. Read can show a run average. Write waits for fresh timing on servers with the generation gauge. Servers exposing only counters retain the **Decode counters** calculation based on changes in "tokens_predicted_total" and "tokens_predicted_seconds_total". These counters can include first tokens. The same fallback applies to multiple series with no single native rate. Idle polls preserve the last timestamp. Run averages are excluded from session statistics.

The capture adapter prefers the request's prompt_per_second and predicted_per_second. It can use predicted_per_token_ms when the speed is missing. Older responses exposing only counts and durations use prompt_n and prompt_ms or predicted_n and predicted_ms. Zero or one generated token yields no Write measurement.

[llama.cpp server documentation](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md)

## Custom engine hook

Return an additional top-level token_speedometer object in a JSON response or a streamed JSON event. It must contain measured engine phase data, not client wall-clock approximations:

- uncached_prompt_tokens: nonnegative token count actually processed
- prefill_seconds: native prompt-processing duration
- output_tokens: number of generated tokens including the first
- decode_seconds: native first-to-last generated-token duration

Read is uncached_prompt_tokens/prefill_seconds; Write is (output_tokens-1)/decode_seconds. Missing/zero durations remain unavailable. Ordinary OpenAI usage is deliberately insufficient. Extend response_timing in token_speedometer/adapters.py for engines with another documented native format.

## Display freshness and concurrency

The GUI refreshes four times per second. Metrics are normally polled once per second. Changing either cadence does not change a native speed. A held reading includes its age, or Run average where the last request time is unknown. Completed rates return to 0.0 tok/s after five seconds without activity. For an unfinished Ollama stream, a gap of five seconds changes the live label to Last interval. That dated interval expires after two minutes if no further timing arrives. Display timeouts leave original engine measurements and session history unchanged.

Ollama capture shows the latest completed request for the selected model. vLLM and llama.cpp metrics can combine work since the last poll. Neither is advertised as aggregate server throughput or a comparable GPU benchmark without controlling the workload and engine conventions.

## Session graphs and summaries

A reading enters the graph once, when that phase has a new measurement timestamp and a valid speed. A held value, idle placeholder, unavailable phase or initial cumulative run average adds no point. Ollama and LM Studio events with identified models are recorded as they arrive, even across multiple switches between display updates. Engines that report aggregate metrics can produce fewer points than requests.

Each dial keeps its latest 60 qualifying readings in memory and scales from zero to its own visible maximum. Horizontal position shows measurement order. The newest point is on the right. **Peak** is the largest observed rate and **Average** is the arithmetic mean of the observed rates, including earlier readings that have scrolled off the graph. Each observed rate has equal weight in the session average. A single engine reading can itself reflect multiple requests weighted by engine time.

History is grouped by engine, endpoint and model, with room for 24 recently observed combinations. Leave the model filter blank to follow activity. Switching back restores that model's graphs and both summaries. Reset clears every model and excludes earlier measurements. Closing the widget clears history and keeps the choice of Peak or Average.

LM Studio events identify the model directly. Ollama desktop timing lines omit its name, so the Store edition checks the verified server's running models on task start and fresh timing events. A single resident model is an inference. During immediate unload, an empty list or timeout can use the same runner, slot and task's recent match for up to 120 seconds after start or 12 seconds after a live reading. Runner changes, slot reuse and conflicting identities invalidate that match. When a model cannot be identified, the meter shows rates without changing any model's history. Later identification never relabels those readings.

## LM Studio native API

The LM Studio adapter copies final `stats.tokens_per_second` as Write. Native v1 JSON and streaming `chat.end.result`, plus non-streaming v0 completions/chat responses, share this field. Tested v0 streams omitted generation speed and remain unavailable. The native event feed uses the same rule. When the engine reports zero or one output token, Write waits for a timed reply and the graph, peak and average skip that sample. Longer replies retain their reported speed. Missing, negative or non-finite rates remain unavailable.

Read stays unavailable: documented TTFT and prompt-progress notifications do not provide isolated native prefill time. The adapter does not infer phase timing from packet arrivals or divide input tokens by TTFT. It reports final-response timing rather than continuous live decode. See [LM Studio setup and limitations](LM_STUDIO.md).
