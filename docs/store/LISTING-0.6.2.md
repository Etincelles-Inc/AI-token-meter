# Etincelles Token Meter · Microsoft Store update 0.6.2

[Etincelles Token Meter 0.6.2](https://apps.microsoft.com/detail/9NPH99L94WFN) was published on December 30, 2026. This document records the English (United States) listing and the steps used to prepare Submission 3. The last two fields are for Microsoft reviewers.

## Submission 3 checklist

1. Open **Etincelles Token Meter → Product release → Product update in draft → Packages**. The starting draft carries over 0.6.1.0. Upload **EtincellesTokenMeter-0.6.2.0-x64-STORE-R2.msix** from final-assets. If you already uploaded the earlier 0.6.2.0 draft package, remove that upload and replace it with R2. Both files have the same internal version. Keep **Windows 10/11 Desktop** checked. Confirm version **0.6.2.0**, x64, minimum 10.0.19041.0. Allow the new package to supersede 0.6.1.0 for the same devices. Leave gradual rollout and mandatory update off for a normal release. Wait for validation and select **Save**.
2. Open **Store listings → Languages supported in packages → English (United States)**. Paste What's new, Short description and Description into their matching fields. Replace any feature or caption that tells people to reset when changing models. Keep existing logos. Use the numbered PNGs in **Screenshots** under **Desktop** and save the listing.
3. Check **Properties** and the public links below. Publish the revised [privacy policy](PRIVACY.md) and [support instructions](SUPPORT.md) at the existing project locations before release. Check the live pages for 0.6.2 details about model detection and Microsoft Store update checks. There is no need to create a second Store listing.
4. In **Submission options**, review **Restricted capabilities**. Use the runFullTrust text below if requested. Open **Additional Testing Information**, paste the testing notes in **Description** and choose **Save description**. Leave credentials empty. Save the submission options. If the public pages are still pending, choose **Don't publish this submission until I select Publish now** before submitting.
5. Verify the existing markets, audience, age ratings and **Pricing and availability**. The intended US base price is $1.99 with **No free trial**. Check the actual trial selection in the draft. Leave unrelated fields unchanged.
6. On the summary, confirm that Packages lists the new validated 0.6.2.0 package and the English listing is complete. Review the publishing choice and [release checks](RELEASE-0.6.2.md). Select **Submit for certification** only when ready. Keep ZIP files, reports, text files and checksums local.

See Microsoft's [update instructions](https://learn.microsoft.com/en-us/windows/apps/publish/publish-your-app/msix/publish-update-to-your-app-on-store), [listing fields](https://learn.microsoft.com/en-us/windows/apps/publish/publish-your-app/msix/add-and-edit-store-listing-info), [screenshot requirements](https://learn.microsoft.com/en-us/windows/apps/publish/publish-your-app/msix/screenshots-and-images) and [submission options](https://learn.microsoft.com/en-us/windows/apps/publish/publish-your-app/msix/manage-submission-options).

## What's new

Switch models without resetting the meter. Each identified model now has its own graphs, peaks and averages. Switch back to pick up where you left off. On supported Ollama setups, you can watch Write speed during longer replies, including when you use ollama run. The widget also lets you know when Microsoft Store offers a newer version. You can check anytime from the three-dot menu.

## Short description

See how fast your local AI reads prompts and writes answers. Compare recent speeds, peaks and averages for each model on your Windows desktop.

## Description

How fast is your local AI? Etincelles Token Meter puts two dials on your Windows desktop. Read shows how fast the model processes your prompt. Write shows how fast it generates text. Both use tokens per second.

Compare models as you work. Each identified model has its own graphs, peak speeds and averages for the current session. Switch back to a model and its history returns with the next identified reading. Hover over a graph to inspect up to 60 recent readings. Choose Peak or Average from the three-dot menu.

The dials return to zero after about five seconds of inactivity. Your graphs and summaries stay visible. Reset session clears every model's history. Closing the widget clears the readings and keeps your display preferences.

Use your usual AI client. With your approval, the widget can read existing Ollama timing logs or use the installed LM Studio CLI to receive prediction statistics. It can also read supported metrics from llama.cpp and vLLM when those metrics are available.

On supported Ollama setups, longer replies can show Write speed while the model is working. Final speeds appear when the request finishes. For reliable model identification, keep one Ollama model loaded at a time. If the meter cannot tell which model produced a reading, it keeps that reading out of model history. LM Studio reports Write at completion and does not supply separate Read timing.

Requires an x64 PC running Windows 10 build 19041 or later, including Windows 11. You supply the AI engine and model. Available measurements depend on the engine and its timing data. No Etincelles account is required. The widget saves no prompts or responses.

The Microsoft Store manages installation and updates. When an update is available for your device, the widget can open the Store listing. Free portable and source editions are also available on GitHub under the MIT license.

## Features

- Separate Read and Write dials in tokens per second
- Independent graphs, peaks and averages for each identified model and server
- Up to 60 recent readings per graph with values on hover
- Live Write speed during longer replies on supported Ollama setups
- Automatic detection of supported local AI engines
- Light, dark and system themes with an always-on-top option
- Microsoft Store update notices and a manual update check

## Desktop screenshots

1. **01-Ollama-7B-Peak.png** — Track Read and Write speeds and see the peaks for one model in dark mode.
2. **02-Ollama-1.5B-Average.png** — Switch to a smaller model to see its own graphs and average speeds in light mode.
3. **03-Ollama-7B-Resumed.png** — Return to the 7B model to continue its history from 12 readings to 14.
4. **04-LM-Studio-Write.png** — LM Studio supplies Write speed at completion. Read stays unavailable without prefill timing.

## Public links

- [Privacy policy](https://github.com/Etincelles-Inc/AI-token-meter/blob/main/docs/store/PRIVACY.md)
- [Publisher website](https://www.axrt.space/Etincelles-inc)
- [Private support on Telegram](https://t.me/AxRTspace?direct)

The [GitHub issue tracker](https://github.com/Etincelles-Inc/AI-token-meter/issues) is also available for public technical reports.

## Restricted capability · runFullTrust

Etincelles Token Meter needs runFullTrust to run its desktop widget and access native timing data outside the app container. It identifies local AI servers by port and process ID. With user approval, it reads existing Ollama logs, checks loaded models and runs the installed LM Studio CLI for statistics. It closes its subscriber on exit and needs no administrator rights.

## Notes for certification

No app sign-in or credentials are required. Live speeds require a separate local engine and model. Without a compatible feed the widget shows a waiting status. You can still test the menu and themes.

1. Start Ollama for Windows with native runner timing logs. Open the widget before sending a prompt. Leave Engine on Auto and approve Automatic setup. For an upgrade, check Use automatic detection and Automatic setup in the three-dot menu.
2. Ask a local model to list ten cities with a fact about each. Longer replies may show live Write. Check final Read and Write in tok/s at completion.
3. Use a second model, then return to the first. Keep only one Ollama model loaded at a time. Check that each model resumes its own graphs. Switch Session summary between Peak and Average. After about five seconds idle the dials return to zero. Reset session clears all histories.
4. With LM Studio's local server and CLI, expect Write at completion and no Read. A one-token reply has no timed Write interval.
5. Check for updates queries Microsoft Store. A notice requires a newer version offered to this device.
