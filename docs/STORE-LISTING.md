> Use the [0.6.2 update copy](store/LISTING-0.6.2.md), [privacy policy](store/PRIVACY.md) and [support guide](store/SUPPORT.md). The [0.6.1 update](store/LISTING-0.6.1.md), [0.6.0 submission](store/LISTING-0.6.0.md) and earlier listing text below are historical.

> Current commerce decision (2026-12-10): one-time paid MSIX download through Microsoft Store payments. External activation is superseded. The historical listing below is not the final 0.6 listing; follow [current readiness](MSIX-NATIVE-READINESS.md) and [purchase/licensing plan](ACTIVATION.md).

> The text below describes the earlier 0.4.0rc1 MSIX candidate. The 0.5.0.dev2 traditional-installer candidate adds supported automatic integration and restore-before-remove behavior; its customer listing/privacy text must be reviewed against [WIN32-STORE-READINESS.md](WIN32-STORE-READINESS.md) before submission. Do not reuse historical removal/configuration claims for a new release.

# Store listing and privacy draft - owner review required

## Product

Name: Etincelles Token Meter (subject to reservation availability).
Short description: Read and Write token-speed dials for supported local AI engines.
Category candidate: Developer tools. Price proposal: US $1.99; owner chooses final price, markets and tax-inclusive equivalents in Partner Center. The source stays MIT licensed.

## Description

See how quickly your local AI processes prompts and generates text. Etincelles Token Meter is a compact, rounded desktop widget with Read/prefill and Write/decode speedometers, numeric tokens-per-second readings, and the official Etincelles green and gold appearance. Dark mode follows Windows and uses neon accents.

Automatic discovery finds supported local inference servers, including custom ports, keeps watching for new or restarted connections, and follows activity without choosing a model manually. A detected-connections view and manual overrides remain available. Dials return to zero after five seconds idle.

Works with native timing from vLLM, llama.cpp, Ollama and LM Studio, with integration requirements below. Rates come from the engine's token counts and phase durations; the widget does not substitute network speed or GPU utilization for token speed.

Important requirements:
- You must already have a supported inference server running. No AI model, GPU driver, inference engine or AI subscription is included.
- vLLM and llama.cpp need an accessible native metrics endpoint; llama.cpp metrics must be enabled on the server.
- Ollama and LM Studio need API requests routed through the widget's local capture URL. Their built-in chats that bypass it cannot be monitored. Completed-response timing updates at completion, rather than continuously during generation.
- LM Studio native API provides Write timing; isolated native Read timing is unavailable. Ordinary OpenAI usage counts alone do not provide native phase speeds.
- Windows x64; an internet connection is not needed for local monitoring. Optional remote servers must be configured separately. No promise of every engine/version/model or remote automatic discovery.

Features: automatic local discovery and retry; active-connection selection; native timing capability report; rounded draggable widget; always-on-top option; automatic light/neon-dark appearance; five-second idle zero; Windows-managed removal.

## Privacy policy draft

Etincelles Token Meter does not include analytics, advertising, telemetry or a cloud account. It reads local listening socket addresses and requests engine metadata/timing from supported local servers or a server the user explicitly configures. It does not scan the LAN, read model files, or inspect process command lines.

The optional local capture proxy processes API request/response content in memory to forward it to the selected engine. It retains numeric timing and model identifiers in memory, not prompt/response histories. It does not write prompts, responses or API keys to application logs. Settings contain connection addresses, preferences and, optionally, the NAME of an environment variable holding a key, not the key value. Windows or a separately operated engine may maintain their own logs under their own policies.

The proxy is bound to this computer's loopback interface. Other programs on the same computer can access loopback services. Requests continue to the engine selected by the user/discovery; the widget does not send them to an Etincelles service. Users of remote engines remain responsible for that engine's data policy and network security.

The Store edition stores preferences in its Windows package data. Remove it using Windows Settings > Apps. If an AI client uses the capture URL, restore its original engine address before closing/removing the widget.

Before publishing this policy, add the company's approved contact/support location and hosting URL. Do not submit this draft with missing contact details.

## Certification tester notes

Launch with an existing local supported server. With no server running, the app remains responsive and explains that it is looking for one; this is expected. For llama.cpp start a small installed model with --metrics on a loopback port, then make a request from a normal client. The widget should identify the engine, show native rates, and zero them after five seconds idle. Use Options > Detected engines and Connection capabilities to see why an adapter may not expose both rates.

No credentials or model weights are included in the package. Capture-only timing can be exercised with native Ollama or LM Studio requests through Copy capture URL. Store self-install/uninstall/startup controls are disabled because Windows manages the package. See STORE-READINESS.md for the retained optional certification finding.

The first review screenshot is [windows-dark-idle.png](store/screenshots/windows-dark-idle.png), a 1366x768 presentation of the actual packaged Windows widget, captioned as idle. Screenshots must show the actual packaged app; illustrate idle and measured activity, explain that speeds vary by engine/model/hardware, and avoid portraying example numbers as a performance guarantee. No upload or publishing has been performed.
