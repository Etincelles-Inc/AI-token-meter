# Etincelles Token Meter

**Version 0.6.2** is available in the [Microsoft Store](https://apps.microsoft.com/detail/9NPH99L94WFN). Each identified model and server keeps its own session graphs, peaks and averages. The Store edition also shows live Write speed during longer replies on supported Ollama setups and checks for updates. See the [release notes](docs/store/RELEASE-0.6.2.md) and [publisher page](https://axrt.space/Etincelles-inc).

A rounded, borderless desktop bubble in the official **Etincelles green, white and gold** palette, with **Read / prefill** and **Write / decode** speedometers and numeric tok/s readouts. The widget includes custom window controls and optional always-on-top. The portable edition also offers start at login and a user-level uninstaller. Automatic mode discovers supported local servers and follows their activity; manual engine/model settings remain available.

The repository was created as AI-token-meter. The application's name is **Etincelles Token Meter**.

![Etincelles Token Meter bubble appearance](docs/images/etincelles-bubble.png)

*Appearance preview with illustrative readings; these numbers are not a benchmark.*

## Official Etincelles appearance

The palette is sampled from the supplied logo: green **#95C06D**, warm white **#FFFFFE**, and gold **#E1D753**. Darker green and gold text keeps the numbers readable on white. The original logo PNGs are included unchanged.

Drag the logo or header to move the bubble. The custom header provides **Options (three dots)**, **Minimize**, and **Close**. There is no operating-system title bar around the main widget. Settings and confirmation dialogs open separately. Windows uses a native rounded window region; Linux uses an undecorated GTK window and rounded window shape.

**Automatic appearance:** the widget follows the desktop by default and updates within about two seconds. On Windows it follows the default app color mode; on Linux it uses the desktop appearance portal, GNOME preference, or GTK theme fallback. It reads preferences without changing desktop settings.

Use **Options > Appearance > Follow desktop / Light / Dark (neon)** to override it. Dark mode uses neon green **#A8FF4F** and neon gold **#FFE44D**, with subtle meter glows. Light mode keeps the original official palette; the supplied logo is unchanged. Theme changes preserve current measurements and capture history.

![Neon dark appearance](docs/images/etincelles-dark.png)

*Appearance preview with illustrative readings, not a benchmark.*

See [branding details](docs/BRANDING.md).

## Compatibility

| Engine / interface | Connection | Timing and update behavior |
| --- | --- | --- |
| vLLM | Poll its existing /metrics endpoint | Uncached prefill time; live engine-timed decode when counters are available; completed-request fallback |
| llama.cpp server | Poll /metrics with server metrics enabled | Native batch prefill and generation rates when available. Older servers can use [counter deltas](docs/MEASUREMENTS.md#llamacpp). |
| Ollama | Send /api/chat or /api/generate requests through this widget's local capture proxy | Native final-response timing; updates when each request finishes |
| Ollama Windows desktop, supported native timing logs (MSIX) | After consent, verify the local listener and check loaded models on task or timing events | Live Write when the runner reports progress. Final Read and Write use native runner rates, which can differ from API timing. |
| LM Studio native v1 / v0 API | Capture proxy | Final generation speed (Write) from v1 JSON/SSE or v0 JSON; native prefill (Read) and continuous live decode are unavailable |
| LM Studio native prediction events | Opt-in automatic subscription using the installed lms CLI/local API | Native completed-request Write; Read remains unavailable; no client URL change |
| Engines returning llama.cpp timings | Capture proxy | Engine-reported prompt and predicted rates |
| Custom engine | Capture proxy with the documented timing hook | Native measured phase durations supplied by the engine |
| OpenAI-compatible API with usage counts only | Capture proxy can forward requests | Native timing **unavailable**; counts alone cannot produce phase speed |

Model independence does not mean every engine exposes timing. No GPU-specific library, model download, cloud account or API subscription is required by the widget. An inference engine must already be running. Engine metric names and response extensions vary by version.

### Automatic detection and recovery

Leave the engine set to **auto**. The widget checks common ports and reads the computer's local listening sockets, then identifies supported protocols, including custom ports. It continues watching for newly started or restarted servers. No model files or process command lines are read, no LAN subnet is scanned, and no engine configuration is changed. An explicitly configured remote URL remains an optional seed.

Detected connections stay available simultaneously. The dials show an active/queued connection, otherwise the latest measured activity; **Options > Detected engines** lists all detected endpoints. They are not combined into an invented aggregate speed. Discovery is asynchronous, retries after each scan, and existing connections are sampled roughly once per second. Large numbers of slow listeners can delay a scan. Auto remains enabled after discovery, theme changes and restarts.

Detection and timing access are separate. The MSIX edition automatically connects to available native vLLM/llama.cpp metrics, installed LM Studio event streams, and supported existing Ollama Windows desktop logs. It does not enable missing metrics, restart engines, edit shortcuts or reroute clients. After one-time consent, the meter keeps numeric readings and relevant model identifiers in memory for display. Protected endpoints still need explicit authorized access. Portable editions retain their earlier capture/integration options. See [supported integration limits](docs/AUTOMATIC-SETUP.md).

Manual overrides and the custom native timing hook remain available. Automatic custom-port enumeration is validated on Windows; Linux uses `ss` when present and common ports otherwise. macOS and Windows ARM packages have not been validated.

### Connection capabilities and adapter foundation

The bundled engine registry supplies the available integrations to configuration validation, both frontends, automatic detection, model discovery and the collectors. Existing vLLM and llama.cpp collectors are separate, and captured native response formats have a shared registration point. LM Studio is the first additional adapter built on this foundation. Native v1 model discovery falls back to v0 only when the newer endpoint is absent; authentication errors remain visible. Embedding and decision models are excluded from generation-model choices.

Open **Options > Connection capabilities** for a snapshot of the selected connection. Read, Write and live decode updates are reported separately:

- **Timing fields reported**: the current connection supplied the native fields used by that feature. A timed request may still be needed before a numerical rate is available.
- **Not reported by this connection**: the observed data did not supply the required native timing fields.
- **Not yet verified**: no suitable engine data has been received, or the connection is unavailable.

These are observations about the selected connection/model or aggregate model selection, not promises about every engine version or model. Completed-response timing does not imply continuous live timing. Ordinary API usage counts alone still never become native speed readings.

Source-install diagnostics:

- `python -m token_speedometer --list-engines` lists bundled integrations without loading settings or opening a connection.
- `python -m token_speedometer --check-connection --backend vllm --upstream http://127.0.0.1:8000` reads the available timing fields without generating inference work, starting a capture proxy or saving overridden preferences.
- A capture-only engine health check verifies reachability. Native timing remains unverified until an application's normal request returns timing through the capture proxy.

See the [LM Studio setup guide](docs/LM_STUDIO.md), [measurement details](docs/MEASUREMENTS.md) and [validation](docs/VALIDATION.md) for tested scope. This is not a benchmark ranking between GPUs.

## Windows

The **Microsoft Store edition** runs on x64 Windows 10 (build 19041 or later) and Windows 11. Microsoft handles payment, signing, installation and updates. Microsoft certified and published version 0.6.2.0. The [release review](docs/store/RELEASE-0.6.2.md) describes the checks performed on each build.

The MSIX edition connects to supported existing native feeds after consent and has no capture URL. Remove it through Windows Settings > Apps; no client URL restoration is needed. Missing native feeds remain unavailable. Start-at-login is not enabled in this edition.

Starting with 0.6.2, the Microsoft Store edition checks for an update shortly after launch and every six hours while open. Select **Update available in Microsoft Store** under the title to open the [app listing](https://apps.microsoft.com/detail/9NPH99L94WFN), or use **⋯ → Check for updates**. Microsoft decides which updates are available to each device. The widget never starts an installation. Portable builds and local previews skip Store checks.

**Portable executable/source instructions below:** these retain the capture proxy and optional client integration. They are different from the native-only Store edition.

Download a Windows executable from [Releases](https://github.com/Etincelles-Inc/AI-token-meter/releases), when available, or build it using the script below.

1. Open EtincellesTokenMeter.exe.
2. Leave **auto** selected. Already running supported local servers are detected; start a server later and the widget keeps looking. Existing installations pinned to a manual engine can choose **Options > Use automatic detection**.
3. With vLLM or llama.cpp metrics, readings arrive without changing application requests.
4. With Ollama, click **Copy capture URL** and use that URL in the application's Ollama connection. The default is http://127.0.0.1:18630. Keep the widget open while using this URL.

The capture URL is the base URL: retain /api/chat, /api/generate or the appropriate API path used by the client. In the portable capture path, direct Ollama requests bypass the proxy. The MSIX native-log path can observe supported direct requests after consent. Ollama's OpenAI compatibility endpoint may omit native timings; use its native /api endpoints for readings.

For standalone executable shortcuts, choose **Options > Install for this user**, then open the installed shortcut. Installation requires no administrator rights. Start at login is optional.

To remove it, choose **Options > Uninstall**, the **Uninstall Etincelles Token Meter** Start menu shortcut, or run the executable with --uninstall --yes. Close other instances first. Change clients back to the engine's original base URL before removing or closing a capture proxy they use.

The MSIX edition is installed/updated by Microsoft Store and removed through **Windows Settings > Apps**. Its settings are kept in package LocalState, separate from standalone settings. Self-install/uninstall and the standalone start-at-login shortcut are disabled in this edition. See [current Store preparation](docs/MSIX-NATIVE-READINESS.md).

## Python source / Linux

Python 3.10+ and a desktop GUI are required. The runtime uses Python's standard library and PyYAML for safe, byte-preserving supported-client setup. Install source dependencies with `python -m pip install .`. Windows Python normally includes Tk. Linux needs either Tkinter, or GTK 3 with PyGObject and Cairo; the widget automatically falls back to GTK when Tkinter is absent. For example, Ubuntu packages python3-tk or python3-gi plus python3-cairo and gir1.2-gtk-3.0 provide these frontends.

From a checkout:
- python -m token_speedometer
- python -m token_speedometer --backend ollama --upstream http://127.0.0.1:11434
- python -m token_speedometer --backend vllm --upstream http://127.0.0.1:8000 --model your-served-model
- python -m token_speedometer --headless --backend ollama --upstream http://127.0.0.1:11434
- python -m token_speedometer --samples 5
- python -m token_speedometer --install
- python -m token_speedometer --uninstall --yes

Optional package installation: python -m pip install .; the command is etincelles-token-meter. The widget's user-level uninstaller removes its copied desktop installation. If installed with pip, also use python -m pip uninstall etincelles-token-meter to remove the Python package.

Configuration is stored at %USERPROFILE%/.etincelles-token-meter on Windows and ~/.config/etincelles-token-meter on Linux. Linux source installation copies the application to ~/.local/share/etincelles-token-meter and creates application-menu entries plus desktop shortcuts when a Desktop folder exists. It keeps using the Python interpreter that performed installation.

## Reading the dials

- **Read** measures engine prompt processing, not disk reads or network download.
- **Write** measures engine generation, not disk writes.
- A held reading shows its age. After five seconds with no active or queued requests, available dials show 0.0 tok/s until each receives a new reading. A phase with no native measurement stays unavailable. Starting a request alone does not revive an old measurement.
- **Run average** is explicitly labeled when existing cumulative metrics cannot identify the last individual request.
- Multiple requests within a metrics interval yield a time-weighted rate; this is not aggregate tokens per wall-clock second.
- The dial range grows automatically. Each graph shows up to 60 recent measurements, with the newest on the right. Hover over a point in the Windows widget to inspect the reading. Each graph scales independently.
- Choose **Options > Session summary > Peak** (default) or **Average**. Each summary uses all qualifying readings for that source since launch or reset. Idle zeros, held values and initial run averages are excluded. **Reset session** clears both graphs and summaries for all sources. Closing the widget clears the data and keeps your display preference.
- Choose **Use automatic detection** or leave **Model** blank for your selected engine. Switch back to a previous model to resume its graphs and summaries when the next identified activity arrives. The widget keeps up to 24 recent combinations of engine, server and model.
- On Windows, the native preview and MSIX edition can follow direct `ollama run` commands with **Automatic setup** enabled. Start the meter before sending a prompt. Supported runners report live Write during longer replies. Read, final Write and session statistics arrive at completion. Short replies may finish before the first progress report.
- The meter infers the Ollama model from a single loaded model on the verified server. An immediate unload can still match a recently identified request. If the model remains unknown or several are loaded, rates can appear without affecting any model's history. For reliable comparisons, keep one model loaded through completion.
- The portable capture proxy needs the client to use its capture address. Ollama API capture and LM Studio prediction statistics report speeds at completion. LM Studio supplies a model identifier and Write timing. Read stays unavailable without a measured prefill time.

## Privacy and connection security

No prompts, responses or API keys are written to logs. The loopback capture proxy must temporarily process request and response bytes to forward them; it retains only model identifiers and numeric timing in memory. There is no telemetry or cloud service.

The proxy listens only on 127.0.0.1, accepts requests up to 32 MiB, and is a lightweight local client connection, not a production multi-user API gateway. Auth headers are forwarded. To supply a server key without storing it in settings, enter an environment-variable **name** in Engine / model and set that variable before launching. Do not put credentials in URLs or publish your configuration.

For a remote engine, use a trusted encrypted network connection or SSH tunnel. Do not expose the capture port to your LAN or the internet. Other local programs can access loopback services.

## Build and test

- python -m unittest discover -s tests -v
- powershell -File tools/build_windows.ps1
- python -m build

The Windows build is a standalone, unsigned executable. PyInstaller's distribution exception permits distributing applications under their own license; its bundled third-party notices should accompany binary releases. See [PyInstaller licensing](https://pyinstaller.org/en/stable/license.html).

## License

MIT, copyright 2026 Etincelles-Inc. See [LICENSE](LICENSE).
