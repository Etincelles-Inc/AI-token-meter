# LM Studio development validation - 2026-11-01

Etincelles Token Meter 0.4.0.dev2 - local candidate, not the published 0.3.0 release.

- 95 automated tests pass on Windows 11 / Python 3.13.5 and Spark Linux / Arm64 / Python 3.12.3. Source and tests compile on both.
- LM Studio discovery uses the native v1 catalogue, with v0 fallback only for HTTP 404/405. Tests distinguish authentication/server failures, generic OpenAI lists, generation versus embedding/decision models, and loaded instance aliases.
- Native generation speed is copied exactly. Invalid/missing/non-finite/out-of-range values stay unavailable. Native Read is never inferred from TTFT. The unavailable Read dial stays unavailable after five idle seconds.
- Streaming coverage includes named SSE events, multiple data lines, arbitrary byte boundaries, split UTF-8, CR/LF delimiters, final incomplete lines, oversized-record rejection, and unchanged forwarding/auth headers. Existing Ollama NDJSON regressions pass.
- A temporary official llmster 0.0.27+1 instance was tested on the RTX 4090, using its bundled llama.cpp CUDA runtime 2.66.0. The existing Qwen2.5-Coder 1.5B base Q4_K_M GGUF was reused by hard link, with GPU offload requested and a 2,048-token test context. No new generation-model weights were downloaded.
- Real native v1 JSON and SSE requests, plus v0 chat and text JSON requests, matched engine-reported Write speed exactly. Native Read was unavailable. Tests used short 32-output-token requests; these checks verify measurement agreement, not representative performance or quality of larger models.
- The tested v0 chat/text streaming endpoints omitted generation speed. They were forwarded successfully with Write unavailable. Use v1 for streaming timing.
- The standalone Windows candidate was exercised against that real engine, matched its native Write reading, and exited normally. Candidate packages include the new adapter and streaming module. No installed widget was upgraded or public release published.
- The temporary model server was stopped, its settings pointer restored, and downloaded engine/test runtime files removed after validation. The original model remained intact. The ATOM vLLM server was not restarted.

This is native API capture support. LM Studio desktop chat does not pass through this proxy, and ordinary OpenAI/Anthropic-compatible usage counts alone are insufficient. Live testing covers this Windows/CUDA/core/model combination; other model families, macOS and store packaging remain unverified.

# Development validation - 2026-11-01

Etincelles Token Meter 0.4.0.dev1 - compatibility foundation candidate.

- 77 automated tests pass on Windows 11 / Python 3.13.5 and Spark Linux / Arm64 / Python 3.12. Source and tests compile on both.
- Existing timing-math, native capture, idle display, installer and appearance regressions remain covered. New tests cover registry selection, model-switch counter baselines, partial/missing timing fields, capture health versus timing verification, offline report state, and read-only diagnostics.
- Diagnostic commands do not start a proxy, submit inference work or save overridden preferences. Installation and diagnostic modes are mutually exclusive.
- Live read-only checks against the existing ATOM vLLM server report native Read, Write and live decode fields. Existing Windows Ollama health is recognized while native timing correctly remains unverified until a captured response exists.
- The Windows source preview's Options > Connection capabilities dialog was opened and visually reviewed while monitoring the existing ATOM workload. The private preview was then closed.
- The real GTK frontend's capability menu callback and dialog construction passed an automated smoke check with live ATOM metric data. The dialog text was asserted and its content rendered privately for review; automated dialog acknowledgement was used.
- A private 0.4.0.dev1 Python wheel was built. The new registry and capability modules match source, and every packaged Python module compiles.

This candidate adds the extension foundation and connection reports, not another engine family. vLLM, llama.cpp, Ollama and the custom timing hook remain the implemented scope. No installed widget was upgraded, no model server was restarted, and no new performance benchmark or store-readiness claim is made by this change.

# Release validation - 2026-10-31

Etincelles Token Meter 0.3.0 - automatic neon dark mode.

- 59 tests passed on Windows 11 / Python 3.13.5 and Spark Ubuntu / Arm64 / Python 3.12.
- All application modules compile. Existing timing, idle, proxy, installer and native-window regression coverage is retained.
- Windows preference detection covers app-versus-shell priority, missing values and invalid registry types. App appearance has priority in Windows custom color mode.
- Linux detection covers standardized portal values, GNOME color-scheme and GTK fallback behavior.
- Following the desktop, explicit light/dark overrides and changing appearance without clearing timing/capture state have regression coverage.
- Actual Windows and Spark desktop preferences both reported dark mode. Source and standalone Windows previews selected the neon theme automatically.
- Windows appearance menu switching was checked. The Spark GUI was exercised through injected dark/light/dark desktop-preference changes in one running process; desktop settings were not changed.
- Light mode retains the original logo-derived palette. Dark mode uses neon green #A8FF4F and neon gold #FFE44D, with static glow accents and the original unchanged logo.

Native inference measurement math is unchanged from 0.2.0, whose actual RTX 4090/Ollama and Spark/vLLM checks matched engine timing. This appearance update does not claim a new performance benchmark. Example images use clearly labeled illustrative readings.

GitHub Actions checks Windows and Ubuntu with Python 3.10 and 3.13. Current remote results are available in the repository's Actions tab. Private settings and validation evidence are excluded from the public source.
