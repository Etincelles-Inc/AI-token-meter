# Etincelles Token Meter support

Company support: [Etincelles-Inc / AI-token-meter issues](https://github.com/Etincelles-Inc/AI-token-meter/issues). Search for an existing report, then open an issue if needed. GitHub issues are public; never include passwords, API keys, payment details, private prompts/output or unredacted engine logs.

For a technical report, include app version, Windows version, engine/version and whether Read, Write or both are unavailable. Describe the steps without private data. The [privacy policy](PRIVACY.md) explains local processing and separate Store/GitHub services.

Leave Engine on Auto and approve native setup if you want supported event/log feeds. The engine must already be running and expose native timing. Missing/disabled metrics are not automatically enabled. Model attribution can be unavailable in Ollama native logs. LM Studio native events provide Write; Read can remain unavailable. Brief completed-request updates and five-second idle zeroing are expected. GPU activity by itself does not imply a token rate.

In 0.6.1, choose **Options > Session summary** for **Peak** or **Average** and hover over either graph to inspect its last 60 readings. **Reset session** clears both graphs and summaries for every source. Use it when comparing different models if Ollama does not provide a model name. Idle zeroes and one-token replies do not lower the Write average. The history clears when you close the widget.

For the Store edition, installation, updates, purchases/refunds and removal use Microsoft Store/Windows. Remove the app under Windows Settings > Apps. There is no capture URL to restore in this edition. Do not install the unsigned submission MSIX from GitHub as a substitute for Store delivery.

The [free GitHub releases](https://github.com/Etincelles-Inc/AI-token-meter/releases) include the portable/source editions. They retain separate capture/integration options; read the repository instructions before using or removing those connections. The source remains MIT licensed. The approved Store base price is US $1.99 with no trial; Store availability and localized prices are controlled by its listing.
