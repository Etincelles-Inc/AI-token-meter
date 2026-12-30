# Automatic setup - development candidate 0.6.0.dev1

This is a Windows-first development integration, not a universal zero-configuration or Store-ready claim. The earlier Store candidate remains separate and unchanged. No upload or publication occurred.

## First launch

A first-run question asks whether to enable automatic integrations. The choice is saved; rejecting it leaves other applications untouched. Options > Automatic setup shows status. In MSIX, Restore AI connections disables native subscriptions without touching external files. Portable editions retain restore behavior for their earlier owned changes.

| Integration | What is automated | Limits |
| --- | --- | --- |
| vLLM / enabled llama.cpp metrics | Discover endpoint/model and read native metrics | No engine changes needed |
| Recognized direct Windows llama-server.exe user shortcuts (portable only) | Add --metrics safely to startup arguments after consent; retain hashes for Undo | Loopback-only profiles; applies at next engine start. Running engines are not stopped/restarted. Terminal commands, Docker, services and wrappers are not rewritten |
| LM Studio native prediction events | Find installed lms CLI and local server, subscribe to native stats with an explicit detected port | No client capture URL change; requires accessible installed CLI/native API. Native Write only; Read stays unavailable |
| Continue local YAML v1 Ollama model entries | Match existing/default local engine URL, create a per-engine capture connection, and update only apiBase scalars | Portable and traditional-installer editions only. Includes generation model entries with explicit URL and ordinary YAML default URLs; legacy JSON supports explicit URL. No remote URLs, embedded credentials, YAML tags/aliases or ambiguous entries |
| Ollama Windows desktop with supported native timing log (MSIX) | Verify the log owner and local listener, read existing timing lines and query the sole loaded model on new activity | No new logging is enabled. Multiple loaded models pause history. Native phase rates may differ from API response timings. Other runners or formats may expose no timing. |
| Other clients / engines | Existing native metrics/events remain available where supported; portable manual capture is retained | No generic timing API exists for all models/engines. MSIX never reroutes a client through itself |

The per-engine capture connection preserves the client's original upstream even when two servers serve the same model name. Model/GPU selection is unnecessary in the meter.

## Restoration and consent boundaries

- Continue comments, indentation, quoting, CRLF, and unrelated settings are preserved. Records retain only changed URLs/scalar text and model-identity hashes, not entire config files or API keys.
- Original client URLs restore on normal close, disable and standalone uninstall. An interrupted session's write-ahead record is recovered next launch. Independent customer edits are preserved; conflicting restore records remain for review.
- Only one meter instance manages client setup at a time. Other instances cannot seize or undo that active setup.
- Startup metrics flags persist for the next normal engine start; Restore AI connections removes flags still owned by the meter. Shortcut argument hashes are retained, not sensitive argument text. Existing engine processes are not controlled.
- Native LM Studio subscription uses its supported log/event interface. Model output may pass through memory; only validated numeric statistics/model identifiers are retained. No prompts/responses are written to meter logs. The app does not enable Ollama's request-body debug logging.
- The meter does not install models, replace engines, intercept encrypted connections or take over another service's port.

## Microsoft Store design

The selected distribution is MSIX, with Microsoft hosting/signing/updates and a separate future Etincelles activation checkout. MSIX creates no proxy, offers no capture URL, changes no external AI settings and does not need an uninstall callback. Settings stay in package LocalState even if a development-home environment override is inherited. An unregistered copy of an MSIX payload fails closed instead of becoming a portable integrator.

The native Ollama feed opens the existing log read-only with sharing that permits engine rotation. Old history and oversized lines are skipped. The parser recognizes runner changes, task starts, live generation rates and final phases. After approval, a new batch of task or timing events can trigger one read-only request to [Ollama's running-model list](https://docs.ollama.com/api/ps) on the verified loopback listener. This request uses no credentials, redirects or proxy. A single loaded name is an inference. A recent match for the same task can survive [immediate unload](https://docs.ollama.com/faq#how-do-i-keep-a-model-loaded-in-memory-or-make-it-unload-immediately). Unidentified readings leave every model's history unchanged. See [measurement rules](MEASUREMENTS.md#session-graphs-and-summaries).

LM Studio supplies the model identifier on each prediction event. Subscribers start inside a Windows kill-on-close Job before execution. The Job includes only new subscriber processes and their descendants and leaves existing inference engines alone.

MSIX blocks external changes on every setup, disable and recovery path, including imported recovery records. Disabled metrics on an engine are not automatically enabled. A compatible feed must already exist; otherwise timing remains unavailable. The earlier traditional installer remains archived rather than being installed alongside MSIX as a cleanup helper.

See [current readiness](MSIX-NATIVE-READINESS.md) for exact test evidence and remaining release gates.

## Evidence and remaining scope

Focused tests cover no-consent behavior, exact YAML/JSON edits and defaults, multiple engine routes, model reordering, restore conflicts, interruption recovery, competing instances, native event parsing/subscriber lifecycle, real Windows shortcut edits and no Store mutation.

On the PC, a temporary official LM Studio runtime with an existing 1.5B model was discovered by the meter in Auto mode using a standard CLI-installation fixture. Engine, model, port and CLI selection were automatic; a request went directly to LM Studio with no capture proxy/client URL change. The meter's native Write rate matched the response exactly, and Read stayed unavailable. This checks one Windows/runtime/model combination, not every LM Studio release or desktop workflow.

The live Ollama capture proof uses an isolated Continue-format client configuration and real native requests; it is not a complete live IDE-extension test. Real Continue hot reload and more client/version families, clean-machine installation, forced termination/removal behavior, Linux/macOS UI and refreshed Store certification remain release checks.

Sources: [LM Studio native event CLI](https://lmstudio.ai/docs/cli/serve/log-stream), [Continue configuration](https://docs.continue.dev/reference), [llama.cpp startup metrics](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md), [Ollama native timing](https://docs.ollama.com/api).
