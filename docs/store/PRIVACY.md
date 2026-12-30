# Etincelles Token Meter privacy policy

Effective date: December 30, 2026. Etincelles Inc operates from Oregon, United States.

## The Microsoft Store edition

Etincelles Token Meter displays native AI inference timing from supported engines that you already run. It includes no Etincelles account, analytics, advertising or app telemetry. It does not send your prompts, generated text, model identifiers, token speeds, connection settings or payment details to Etincelles.

Automatic discovery reads local listening socket addresses and process identifiers to identify supported local engines. It requests engine metadata and available native timing. It does not scan a LAN subnet, inspect process command lines, read model weights or install AI engines. If you explicitly configure a remote engine, the app connects to that address; that engine has its own privacy and security practices.

With your one-time automatic-setup approval, the Store edition may read supported existing Ollama desktop logs and subscribe to native LM Studio statistics using an installed CLI. Starting with 0.6.2 it also asks the verified local Ollama server which models are loaded to identify the source of a reading. Those streams may contain text from your AI activity. The meter processes them locally in memory, discards prompt/output text and retains numeric timing and relevant model identifiers in memory for display. It does not create a prompt or response history. It does not enable engine logging, change AI client addresses or restart inference engines. Engines and Windows can keep their own logs independently of this app.

Preferences are saved locally in the app's Windows package data: connection addresses, selected model, display/appearance choices, automatic-setup choice and optional API-key environment-variable name. The meter does not save the API-key value in its settings. An explicitly selected engine may require credentials, which are used for that connection. Removing the Store package through Windows removes its package data; it does not remove your AI models or other applications' data.

## Free GitHub portable/source editions

The application is also available free on [GitHub](https://github.com/Etincelles-Inc/AI-token-meter) under the included MIT license. A Store purchase pays for that distribution, not exclusive access to the source.

Portable/source editions retain an optional loopback capture proxy and supported client-integration features. If you use capture, requests and responses pass through the local proxy in memory to the selected engine. The app retains numeric timing/model information, not prompt/output histories. With separate setup approval, supported connection settings/shortcuts may be changed and local recovery records retained to restore those changes. Those records are not uploaded to Etincelles. Follow the portable edition's restore/removal instructions before discontinuing a capture connection. These integration changes are disabled in the native-only Store edition.

## Purchases and feedback

Microsoft handles Store checkout, payment information, entitlement and Store diagnostics under its own policies. The meter has no separate Etincelles payment processor or activation-key service. GitHub handles visits, downloads and issue submissions under [GitHub's privacy statement](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement).

Starting with version 0.6.2, the Microsoft Store edition asks Windows to check for app updates after launch, every six hours while open and when you choose **Check for updates**. Microsoft Store services handle these checks. The widget passes no AI activity, model names, readings, engine credentials or prompts to the update service. The notice opens the Store listing only when you select it. Etincelles does not operate an update tracking server.

[Support and privacy questions](https://github.com/Etincelles-Inc/AI-token-meter/issues) can be submitted through the company repository. Issues are public. Share only the minimum information needed; do not post prompts, generated private text, credentials, payment records or personal information. Details you deliberately submit there become visible on GitHub. Using GitHub support is optional; the meter does not upload a support report automatically.

## Changes

Updates to this policy will appear at this page with a revised effective date. Product changes that affect local monitoring or setup permissions will be described with the release. No claim is made that other AI engines, Microsoft or GitHub follow this app's local-data practices.
