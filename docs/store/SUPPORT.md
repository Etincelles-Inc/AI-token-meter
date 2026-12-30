# Etincelles Token Meter support

Company support: [Etincelles-Inc / AI-token-meter issues](https://github.com/Etincelles-Inc/AI-token-meter/issues). Search for an existing report, then open an issue if needed. GitHub issues are public; never include passwords, API keys, payment details, private prompts/output or unredacted engine logs.

For a technical report, include app version, Windows version, engine/version and whether Read, Write or both are unavailable. Describe the steps without private data. The [privacy policy](PRIVACY.md) explains local processing and separate Store/GitHub services.

Open the widget before sending a prompt. Choose **⋯ → Use automatic detection** and approve **Automatic setup** for supported native feeds. The engine must already be running and expose timing data. The widget leaves disabled metrics off. If a dial stays at zero, confirm your client and the meter use the same server and wait for a reply with more than one token to finish. The dials return to zero after about five seconds of inactivity.

Starting with 0.6.2, supported Ollama runners can report live Write speed during longer replies, including direct `ollama run` commands. Check Read and final Write at completion. Keep one model loaded on the monitored Ollama server for reliable identification. If multiple models are loaded or the model is unknown, you may see speeds while history is paused. LM Studio requires its local server and installed CLI. It provides Write at completion, without separate Read timing.

Choose **⋯ → Session summary → Peak** or **Average**. Hover over either graph to see its last 60 readings. In 0.6.2 the next identified reading restores the graph and summary for that engine, server and model. The widget remembers up to 24 combinations per session. Idle time, live progress and one-token replies do not lower the Write average. **Reset session** clears all models, as does closing the widget. In 0.6.1, reset between models if Ollama provides no model name.

For the Store edition, installation, updates, purchases/refunds and removal use Microsoft Store/Windows. Remove the app under Windows Settings > Apps. There is no capture URL to restore in this edition. Do not install the unsigned submission MSIX from GitHub as a substitute for Store delivery.

Starting with the 0.6.2 Store edition, look under the app name for **Update available in Microsoft Store**. Select it to open the [Etincelles Token Meter listing](https://apps.microsoft.com/detail/9NPH99L94WFN). To check yourself, open **⋯ → Check for updates**. The widget checks shortly after launch and every six hours while open. Store rollout and caching can delay the notice. If the Store is offline, local monitoring continues.

On 0.6.1 and earlier, use the Microsoft Store to get the first version with this feature. Windows can also install it automatically if Store updates are enabled. The widget cannot show notifications while closed. GitHub downloads and local test builds are separate.

The [free GitHub releases](https://github.com/Etincelles-Inc/AI-token-meter/releases) include the portable/source editions. They retain separate capture/integration options; read the repository instructions before using or removing those connections. The source remains MIT licensed. The approved Store base price is US $1.99 with no trial; Store availability and localized prices are controlled by its listing.
