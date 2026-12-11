# Release 0.6.0 - 2026-12-11

See [current release validation](store/RELEASE-0.6.0.md): 161 tests pass, full final-identity WACK PASS with zero required failures and one optional finding, and actual current-PC dark/light/activity/idle/keyboard checks completed. Earlier entries below remain historical. Microsoft certification and Store purchase tests are pending.

---

# Reserved Store identity build - 2026-12-11

An unsigned x64 MSIX candidate, package version **0.6.0.0**, was built for the owner-reserved product **9NPH99L94WFN**. The executable is the unchanged **0.6.0.dev1** payload validated below. The owner has selected an upfront Microsoft Store purchase; earlier external-activation plans below are historical.

- Exact supplied Name, Publisher and PublisherDisplayName match the packaged manifest. Windows computes the matching family **EtincellesInc.EtincellesTokenMeter_3fvk8m44qmwp2**.
- MakeAppx schema/package creation passed; **214 block hashes and 2 additional file hashes** verified. All non-manifest payload files are byte-identical to the final validated native test package. x64 PE, native-only marker, logo dimensions and unchanged license/notices verified.
- **3 focused Store boundary tests passed**. No runtime source was edited; the earlier 161-test and live native/removal results apply to the identical executable, under their original test identity and limitations.
- Candidate SHA256: `6c0efbede71bc09bce03986437d8b2b3c3986253e770ac2a860145b94b855135`.
- No real-identity registration, trust changes, upload, Store setting changes or purchase occurred. No app-side licence gate, fresh WACK, clean-machine UI review or Store-delivered purchase is claimed.

See [purchase-test preparation](store/PURCHASE-TESTING.md) and [current readiness](MSIX-NATIVE-READINESS.md). The candidate is prepared for review, not certified or approved for customer release.

---

# Native-only MSIX validation - 2026-12-10

Etincelles Token Meter **0.6.0.dev1**. The selected distribution is Microsoft-hosted/signed/updated MSIX with future Etincelles activation. No payment provider is selected; checkout and activation enforcement are not configured. The development app is unlocked. Nothing was submitted or published.

- **161 automated tests passed** on Windows 11 / Python 3.13.5. New coverage includes strict native-log parsing, no HTTP-latency inference, partial/oversized lines, rotation with share-delete access, truncation, no historical/backlog replay, listener-PID attribution, source/epoch changes, MSIX no-proxy startup, imported-record/disable guards, package-local settings and fail-closed unregistered payloads. Existing native timing, discovery, appearance, installer and idle regressions remain connected.
- A separate NativeTest MSIX was built and schema-validated by MakeAppx, registered in development mode, and exercised in package context. No certificate trust settings were changed; older installed candidates were not upgraded. Package data ignored an inherited external-home override.
- With only first-run consent enabled and default Auto selection, the exact final compiled package discovered the existing Ollama server without engine/model/port/GPU input. A direct native request bypassed the meter entirely. Meter rates matched the existing native runner log exactly: **82.00 Read / 312.79 Write tok/s**. These short existing-1.5B-model observations validate measurement agreement, not representative performance. The existing Ollama log level was INFO; no logging flag, engine/client configuration or service was changed.
- The feed labels model attribution unavailable. Native runner phase rates can differ from Ollama API-response rates (including first-token accounting); the app does not pretend those interfaces are identical. No capture listener or external-change journal was created.
- The actual final application was launched through Windows activation. Removal was synchronized to the real removal API while a direct Ollama stream was active. The request completed with **2,048 output tokens**, remaining active for **5.482 seconds after removal began**. Ollama's PID remained unchanged and Claude's existing 8084 engine remained healthy.
- After removal, the meter had no live instances or registration, Windows had removed its LocalState, and existing Continue configuration fingerprints matched. No external restoration callback was needed because MSIX had created no external dependency. Source-only helper/output files stayed in the private validation workspace.
- Windows subscriber Job tests prove normal close and abrupt owner termination remove both an owned statistics subscriber and its descendant. Subscribers are assigned while suspended, before any code can launch an escaping child. Existing inference processes are never attached. A real LM Studio runtime/MSIX end-to-end check remains a release gate; earlier native-event component evidence is not substituted for that check.
- Final source maps ran before/after changes: **52 programming files**, no reduced/removed connections. Shared portable/installer APIs remain available. Whitespace checks pass. The test-only package identity is blocked from Store submission.

Validation limits: development registration is not a Store-signed installation, final publisher identity or fresh WACK certification. Local UI capture failed through the helper; visual/accessibility review remains pending. Native feeds must already exist; missing/disabled engine metrics are not automatically enabled, and unsupported Ollama log formats remain unavailable. Clean-machine/runtime/client/update tests, public Store identity, payment-provider integration, privacy/support approval and exact-revision release approval remain in [MSIX-NATIVE-READINESS.md](MSIX-NATIVE-READINESS.md).

---

# Store installer cleanup validation - 2026-12-10

Etincelles Token Meter **0.5.0.dev2**, unsigned traditional EXE-installer development candidate. The owner selected this Store distribution path; the earlier MSIX candidate is unchanged and retains its native-only external-edit guard. Nothing was published.

- **145 automated tests passed** on this Windows PC. New coverage includes cold recovery, cooperative process exit, request draining, pending-removal fencing, process-exit races, busy-instance refusal, deleted client configurations, independent customer URL changes and installer ownership. Existing engine timing, appearance, discovery and Store guards remain passing.
- Actual silent test-identity installation exited 0. A real Ollama API request passed through an automatically created Continue-format capture connection. The test edition could edit only its private integration-home fixture, not real customer AI configuration.
- Updating while the test meter was running exited 0, closed only that installation's meter instances, restored the original client bytes and native Windows shortcut arguments, and retained the automatic-setup choice. This exercises the update replacement path using the same development revision; a distinct-version clean-machine upgrade remains a release check.
- The test meter was then forcibly terminated. A deliberately introduced YAML conflict caused the actual uninstaller to exit **1603**, preserving the app, registration, recovery record and exact edited client bytes. Repairing only the deliberate fixture conflict allowed normal Windows-style removal to complete.
- After successful removal, the original client configuration and shortcut arguments matched exactly. The owned app shortcut, registry entry and known application settings were gone. An unrelated file inside the install folder survived, proving that removal did not recursively erase the directory.
- Redirected-directory (junction) and unowned-existing-folder installations both exited **1603**, left their targets/contents untouched and installed no executable.
- Initial live testing exposed an intermittent process-exit race after restoration; the exact-path process query now handles already-exited processes and pending discovery probes stop during shutdown. A direct-run test-harness quoting issue was also corrected. The final end-to-end run passed; earlier failed attempts were not claimed as successful releases.
- NSIS 3.13's portable build compiler was checked against SHA-256 BA63DFFC4410EE89193E1CB5A41989991BD77C61068DA17E3156D136B7B0B3D8. No compiler was installed globally. The final EXE installer is offline, per-user and supports /S; it is explicitly marked UNSIGNED and not ready for submission.
- Source mapping ran before and after edits, with 48 programming files and no reduced/removed connections. Existing helpers and the older standalone/MSIX paths remain connected. Git whitespace checks pass.

No production inference engine was stopped or restarted, no Spark connection was attempted, and the customer's existing meter installation was not upgraded. Temporary test integration files were restored before cleanup.

Remaining customer-release gates: trusted signing of installer/uninstaller/all bundled PE files, owner-approved immutable HTTPS hosting, final Store listing/commerce/privacy/support review, clean-machine and live-IDE reload testing, distinct-version update/cancellation checks, certification of the signed installer, and explicit publication approval. See [WIN32-STORE-READINESS.md](WIN32-STORE-READINESS.md). Earlier MSIX WACK results do not certify this installer.

---

# One-time automatic setup prototype - 2026-12-09

Etincelles Token Meter **0.5.0.dev1**, separate from the earlier 0.4.0rc1 Store candidate. No upload or publication occurred. See [supported scope and release gates](AUTOMATIC-SETUP.md).

- **131 automated tests passed** on the Windows PC. Coverage includes exact client-config restoration, default YAML URLs, customer edits and model reordering, interruption recovery, competing instances, separate upstream capture routes, native event validation/lifecycle, Windows shortcut edits, disabled-metrics detection and Store mutation guards.
- Real LM Studio Auto-mode discovery selected its endpoint, model and installed CLI fixture without engine/model/port configuration. Requests went directly to the engine, without a capture proxy. Native and meter Write both measured **113.21884838170092 tok/s**; Read remained unavailable. This used a temporary official runtime and the existing 1.5B GGUF, not a downloaded model or a complete desktop-chat workflow.
- Real Ollama requests through an automatically created capture connection matched native Read **66.56804733727812** and Write **365.8564470765783 tok/s** exactly. The isolated Continue-format configuration was restored byte-for-byte. This does not establish live IDE-extension configuration reload behavior.
- A separate owned llama.cpp test server was detected with metrics disabled. Automatic setup added --metrics to its private Windows shortcut; after restarting only that test server, native metrics were available. Original shortcut arguments restored exactly. The customer's running inference engine was not restarted.
- The separately built Windows development EXE passed a three-sample headless launch/exit smoke check with automatic setup disabled (exit 0). PyYAML and required runtime notices accompany it. These small requests validate measurement/integration behavior, not representative performance comparisons.
- Source mapping ran before/after changes. The uninstall connection moved into its restore-first nested callback; the existing helper remains called. The subsequent map reported 44 programming files and zero additional reduced/removed connections. Whitespace checks pass.

**Not Store-ready:** packaged mode deliberately blocks external client/shortcut edits until reliable restoration on package removal is solved. Native event monitoring remains supported. No new MSIX certification was run; earlier WACK evidence applies only to 0.4.0rc1. Running customer engines are never automatically restarted. Real Continue hot reload, clean-machine installation, additional clients/platforms and final Store identity/certification remain unverified.

---

# Automatic discovery and Store candidate - 2026-12-09

Etincelles Token Meter **0.4.0rc1**, local Windows x64 candidate. No release uploaded or published. Spark hardware was returned; this work uses the Windows PC only. Earlier results below are historical.

- **114 tests passed** on Windows 11 / Python 3.13.5. Covers arbitrary ports, real Windows listener enumeration, IPv4/IPv6 candidate handling, malformed non-HTTP services, credential origin isolation, redirect rejection, self-proxy exclusion, new/restarted connections, multi-engine activity selection, model changes, capture-source isolation, persistent Auto preference, and Store identity/install guards. Existing native timing, streaming, idle, appearance and installer checks remain passing.
- Default Auto discovered an actual isolated llama.cpp b11249 CUDA 13.4 server on custom port 28761 without an engine, model or port override. The existing Qwen2.5-Coder 1.5B Q4_K_M model ran on the RTX 4090, with GPU offload and a 2,048-token test context; no weights were downloaded. Existing GPU workloads and Ollama were not stopped.
- For a 13-token prompt and 256-token completion, the observed native metrics delta rates were **678.1783 Read** and **288.3412 Write tok/s**; the controller agreed exactly. These are short measurement-validation observations, not representative model-performance claims. llama.cpp's response timing reported 654.2526/287.2136 using slightly different phase/first-token accounting. The meter matches the metrics interface it actually monitors; agreement across different engine timing interfaces is not assumed.
- Auto remained enabled, all discovered connections were listed, and the five-second idle display reset passed. Temporary inference resources were owned separately; no Spark or operational service changes were made.
- MakeAppx validated the unsigned test-identity MSIX. It contains the x64 EXE, original-brand-derived icon sizes, application MIT license and bundled Python/Tcl-Tk/OpenSSL/PyInstaller notices. Its test identity is explicitly blocked from submission mode.
- The registered development package launched as a native rounded bubble and followed Windows dark mode with neon accents. Store install/removal/startup menu restrictions were checked visually. Its saved config was verified under package LocalState with backend auto, separate from the standalone widget.
- Final Windows App Certification Kit **10.0.26100.9457** full run: **OVERALL_RESULT=PASS, PARTIAL_RUN=FALSE**. PerMonitorV2 DPI awareness passes. One OPTIONAL blocked-executable-reference test reports FAIL inside the bundled executable; this is retained and explained in STORE-READINESS.md. Overall PASS is not Microsoft Store acceptance.
- Source connection map ran before and after edits. The initial three reduced detect() links moved to probe_engine() (fetch/series/registry lookup); those shared helpers and prior callers remain. The final map reports 40 programming files and zero additional reduced/removed connections. Git whitespace checks pass.

Remaining release checks: reserve the Store name/exact identity, owner-approved public privacy/support URLs and listing screenshots, final-identity certification and clean-machine/Store installation checks, owner review and explicit upload/publish approval. Current tests do not establish macOS, Windows ARM or every Windows version/engine/model.

---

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
