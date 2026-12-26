# Etincelles Token Meter · Microsoft Store update 0.6.1

Use the existing [Etincelles Token Meter listing](https://apps.microsoft.com/detail/9NPH99L94WFN) for Etincelles Inc. This is the English (United States) handoff. The sections below separate customer copy from private testing notes.

## Partner Center checklist

1. Open **Apps and games > Etincelles Token Meter > Product release**. Resume an existing draft if one exists. Otherwise choose **Start update**. The Store ID is **9NPH99L94WFN**.
2. In **Packages**, upload only **EtincellesTokenMeter-0.6.1.0-x64-STORE.msix** from the final-assets folder. Confirm version **0.6.1.0**, x64 and **Windows 10/11 Desktop**. Check that this version supersedes 0.6.0.0 for the same devices. Resolve any blocking validation errors before saving. This update covers x64 desktops.
3. In **Store listings > English (United States)**, add the What's new text below. Update the description and desktop screenshots to show the new features. Keep the existing branding, logos and verified support information. Use the four PNGs in Screenshots in numbered order.
4. In **Submission options**, review the restricted capability explanation. In **Additional Testing Info**, save the certification notes below. Leave credentials empty. Review the publication setting, especially if the submission will publish automatically after certification.
5. In **Pricing and availability**, verify the intended US base price of $1.99 and **No free trial**. Check that markets and audience have carried forward. Keep the current age ratings and declarations if they still match the app. Check the public support preview and the privacy link.
6. Review the summary. Select **Submit for certification** only when ready to release this update under the selected publishing setting. Keep the review files, test results, source archive and checksums local.

Microsoft's [update instructions](https://learn.microsoft.com/en-us/windows/apps/publish/publish-your-app/msix/publish-update-to-your-app-on-store), [screenshot requirements](https://learn.microsoft.com/en-us/windows/apps/publish/publish-your-app/msix/screenshots-and-images) and [submission options](https://learn.microsoft.com/en-us/windows/apps/publish/publish-your-app/msix/manage-submission-options) describe the corresponding fields.

## What's new

See your fastest speed or your average for the session. Each dial now graphs the last 60 readings. Hover over a point to see its value, or reset the session to compare models. Idle time and one-token replies stay out of your Write average. This update also improves timing labels and the layout on scaled Windows displays.

## Short description

Track how fast your local AI reads prompts and generates text, with session peaks, averages and recent speeds.

## Description

How fast did your model read the prompt? How fast did it write the answer? Etincelles Token Meter shows both speeds in tokens per second on a compact Windows desktop widget.

Read shows prompt processing speed. Write shows text generation speed. Choose Peak or Average to see a summary for each dial. Each graph shows up to 60 recent readings. Hover over a point to see its value. Reset the session before trying a different model or changing your setup.

After about five seconds of inactivity, the live dials return to zero. Your graphs and summaries stay visible while the engine is idle. Reset the session or close the app to clear them. The widget remembers your display preference and keeps session readings in memory. It saves no prompt or response history.

Use your usual AI client. Automatic detection looks for supported local engines. With your approval, the meter can read existing Ollama timing logs or subscribe to LM Studio prediction statistics through its installed CLI. It can also use native metrics already available from llama.cpp and vLLM.

You need a supported running engine and a model. Available readings depend on the engine, version and timing feed. Some speeds appear when a request finishes. LM Studio supplies Write speed without separate Read timing. Ollama logs may omit model names. When that happens, reset the session between models.

Requires Windows 10 build 19041 or later on x64, including Windows 11. You provide the engine, model and any required drivers. No Etincelles account is required. The Microsoft Store manages installation and updates. Free portable and source editions are also available from Etincelles Inc on GitHub under the MIT license.

## Features

- Separate Read and Write dials in tokens per second
- A session peak or average below each live dial
- Up to 60 recent measurements per graph, with values on hover
- Reset session to start a fresh comparison
- Light, dark and system appearance options, plus always on top
- Automatic discovery of supported local AI engines

## Desktop screenshots

1. **01-Dark-Session-Peak.png** — Dark mode shows current speeds and session peaks for 14 Ollama readings.
2. **02-Light-Session-Average.png** — Light mode shows the latest reading and the average across 16 readings.
3. **03-LM-Studio-Write.png** — LM Studio reports Write speed. Read stays blank when prefill timing is unavailable.
4. **04-Idle-History.png** — Idle dials return to zero while the graphs and session peaks stay visible.

## Restricted capability · runFullTrust

Etincelles Token Meter needs runFullTrust to access local AI timing data outside the app container. It identifies servers by listening port and process ID. With user approval, it reads existing Ollama timing logs and runs the installed LM Studio CLI to measure token speeds. It closes its own CLI process when monitoring ends. It requires no elevation and saves no prompts or responses.

## Notes for certification

Version 0.6.1 adds session graphs, Peak and Average summaries, and handling for replies too short to time. No app sign-in or test credentials are required.

1. On Windows x64, start Ollama for Windows with a local model and a runner that emits native timing lines. We tested Ollama 0.40.22 with Qwen2.5-Coder. The engine and model are separate prerequisites for live readings.
2. Launch Etincelles Token Meter. Leave Engine on Auto and approve Automatic setup if prompted. On an existing install, check Automatic setup in the three-dot menu. Wait for the connection.
3. Send a prompt such as "List ten cities and one fact about each" in your usual Ollama client. Wait for completion and check Read and Write in tok/s. Repeat with a different prompt. Hover over both graphs.
4. In the three-dot menu, switch Session summary from Peak to Average. After about five seconds idle, the current dials return to zero and the history remains. Reset session clears both graphs and summaries.
5. With no compatible feed, a waiting message is expected. Ollama can report timing without the model name. If testing LM Studio with its local server and CLI, Write updates on completion and Read stays unavailable. A one-token reply has no timed Write interval.

## Public references

- [Store product](https://apps.microsoft.com/detail/9NPH99L94WFN)
- [Privacy policy](https://github.com/Etincelles-Inc/AI-token-meter/blob/main/docs/store/PRIVACY.md)
- [Technical support](https://github.com/Etincelles-Inc/AI-token-meter/issues)
- [Publisher website](https://www.axrt.space/)
