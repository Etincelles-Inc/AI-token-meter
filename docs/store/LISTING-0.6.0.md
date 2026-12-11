# Microsoft Store listing - 0.6.0 submission draft

Prepared for owner review; not submitted or published. Local certification/visual results: [RELEASE-0.6.0.md](RELEASE-0.6.0.md).

- Product: Etincelles Token Meter; Store ID 9NPH99L94WFN.
- Category proposal: Developer tools.
- Owner-approved commerce: US $1.99 base price, no trial, all available markets. Microsoft determines the displayed local-currency prices/taxes under the selected Store settings; these settings have not yet been saved in Partner Center.
- Privacy URL: https://github.com/Etincelles-Inc/AI-token-meter/blob/main/docs/store/PRIVACY.md
- Support URL: https://github.com/Etincelles-Inc/AI-token-meter/issues
- Website: https://github.com/Etincelles-Inc/AI-token-meter
- Initial audience proposal: Private audience, known tester group, no automatic public-release date. Tester Microsoft accounts must be supplied privately in Partner Center; real paid acquisition requires each tester's approval.

## Short description

Read and Write token-speed dials for supported local AI engines.

## Description

See how quickly your local AI processes prompts and generates text. Etincelles Token Meter is a compact, rounded desktop widget with Read/prefill and Write/decode speedometers, numeric tokens-per-second readings and the official Etincelles green and gold appearance. Dark mode follows Windows and uses neon accents. Dials return to zero after five seconds idle.

Automatic discovery watches supported local engines, including custom ports. After one-time approval, available native metrics, statistics events and supported existing desktop logs supply timing without changing AI client connections. The app does not install a model, start an inference server, enable missing metrics or restart your AI engine.

Native feeds include vLLM and llama.cpp metrics, supported Ollama Windows desktop timing logs and supported LM Studio events. Read/Write availability depends on the engine version and native data. LM Studio native events provide Write; Read may be unavailable. Ollama log model attribution may be unavailable. Completed-request timing updates after that phase finishes; usage counts or GPU utilization alone do not establish native speed. Protected endpoints need explicitly authorized access.

No AI engine, model, GPU driver or AI subscription is included. Requires Windows x64 and a supported running engine. Windows 11 is tested locally; clean Windows device coverage remains pending. No cloud account or Etincelles telemetry is included.

Etincelles Token Meter is also available free on GitHub under the MIT license. The Store purchase is an optional distribution choice with Microsoft-managed installation and updates. No subscription or free trial is offered.

## Certification submission notes

Full local WACK reports PASS, PARTIAL_RUN=FALSE, zero required failures. One optional blocked-executable-reference finding remains disclosed in the release report. runFullTrust supports the native desktop window, local socket/process identification and owned native-statistics subscriber processes. The app runs as the current user; no driver/service is installed and inference engines are not started/stopped.

Current-PC light/dark/activity/idle and keyboard checks passed. Screen-reader, multiple-monitor DPI, real LM Studio native event end-to-end and clean-device tests are not claimed. Store-signed purchase/licence/update checks require restricted Store delivery.

Replace historical 0.4 listing/capture instructions with this text. Review actual current screenshots, age-rating answers and privacy/support links before an approved submission. No Store submission or public release is authorized by this file.
