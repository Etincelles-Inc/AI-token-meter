# Etincelles Token Meter 0.6.2 · Microsoft Store release review

**Microsoft published version 0.6.2.0 on December 30, 2026.** The [Microsoft Store](https://apps.microsoft.com/detail/9NPH99L94WFN) lists the x64 update. This review records the submitted R2 build and its local test results. See the [English listing and submission checklist](LISTING-0.6.2.md) for the submission details.

## Submitted package

| Item | Verified value |
| --- | --- |
| Upload | **EtincellesTokenMeter-0.6.2.0-x64-STORE-R2.msix** |
| Update | 0.6.1.0 → 0.6.2.0 |
| Size | 13,337,799 bytes |
| SHA-256 | `79d79ad5593e818a0d51a1f80e71a2e740945d610cb01b9d8898545594b7c8a4` |
| Package family | EtincellesInc.EtincellesTokenMeter_3fvk8m44qmwp2 |
| Target | Windows.Desktop · x64 · minimum 10.0.19041.0 · en-US |
| Application | TokenMeter · packagedClassicApp · mediumIL |
| Restricted capability | runFullTrust only, unchanged |
| Signing | Unsigned submission package for Microsoft Store signing |

The original 0.6.2 candidate and R2 have the same internal version. R2 fixes a dropped first reading when LM Studio momentarily returns HTTP 500 during a model change. The widget keeps a previously healthy statistics listener connected during the existing grace period of less than 12 seconds since the last successful check. This requires automatic setup. The next poll checks again. First connections, authentication errors and unrelated servers do not get this exception.

## User-visible changes

- Each identified engine, server and model has separate graphs, peaks and averages. Each graph retains its last 60 completed measurements. Session summaries include all its samples. The meter retains the 24 most recently used sources. Reset session and exit clear the histories.
- Supported Ollama runners can report Write during longer responses. The final prompt and generation rates enter history once the response finishes. The meter checks the local server for a single resident model and can keep a confirmed task association after immediate unload. Ambiguous readings stay out of model history.
- The Store edition checks for an offered update about five seconds after startup, every six hours while open and from **⋯ → Check for updates**. A notice opens the Store listing on request. Microsoft Store handles installation. Existing 0.6.1 users must first receive 0.6.2 through the Store before they can see notices for subsequent releases.

## Verification

| Area | Result |
| --- | --- |
| Windows tests | Python 3.10.22 and 3.13.5 each passed 231 of 231 tests. |
| Ubuntu 24.04.3 under WSL | Python 3.10.22 and 3.13.18 each passed 220 tests with 11 platform-specific skips. |
| Package contents | Microsoft MakeAppx created and unpacked the package. Windows AppxPackaging and an independent SHA-256 check verified 9 files and 217 blocks. The Store manifest matches 0.6.1 except for the version. The existing assets, notices and native-only marker remain in place. |
| Built code | Compared all 30 packaged application modules with their source. Only the automatic discovery module changed in the frozen Python application between the first build and R2. The tests cover brief LM Studio failures, the grace limit and error cases. |
| Registered update | A temporary Windows development registration went from 0.6.1.0 to 0.6.2.0. Both versions opened. Windows kept the preferences byte for byte on upgrade. R2 loaded StoreUpdates.dll and retained the light theme, Average, Auto, automatic setup opt-out and topmost setting. |
| Widget | Tested both themes at 100%, 125%, 150%, 175%, 200% and 250% with simulated Store results. Tested manual, automatic, unavailable and offer states. Preview, portable and alternate test identities showed no production Store action. |
| Update checks | The [Windows Store API](https://learn.microsoft.com/en-us/uwp/api/windows.services.store.storecontext.getappandoptionalstorepackageupdatesasync) is limited to the registered Store-signed product. Development and unpackaged checks were refused. The R2 tracker passed a simulated 72 hours with 13 scheduled checks and 200 manual requests merged into one pending check. Eight native cases covered matching and unrelated offers, failure, pending and cancellation. No real future Store offer was available for this review. |
| Screenshots | Four real 1366 × 768 transparent PNGs. Verified that the 691 × 725 widget pixels match the original window capture and all outside pixels are transparent. Both themes and all four model names were inspected. |

### Windows App Certification Kit

**R2 has no completed local kit report.** Windows closed the elevation prompt before the R2 run started. The earlier 0.6.2 candidate passed the full [Windows App Certification Kit](https://learn.microsoft.com/en-us/windows/uwp/debug-test-perf/windows-app-certification-kit) run, version 10.0.26100.9457. All 13 mandatory tests and 10 of 11 optional tests passed. These results describe the earlier file only.

The optional **Blocked executables** test reported CreateProcessW and the strings CSi, CdB, cmd, DNx and reg, the same six static references seen in 0.6.1. Finding a string in a bundled executable does not establish that a command ran. The app launches the installed LM Studio statistics client when enabled. R2 retains the same 150 Windows imports and native code section in the launcher as 0.6.1. The update DLL has the same 84 imports and native code section as in the first 0.6.2 build. These comparisons and Windows package validation cannot predict the result of a full kit rerun.

## Timing, model changes and graph isolation

The test harness loaded the frozen R2 modules from the package and exercised the Tk widget, controller and native monitoring path against isolated local servers. Discovery was restricted to two loopback endpoints and Store mode was selected inside the harness. The separate registration test above checked the real executable. The models were matching Qwen2.5-Coder Q4_K_M files, 1.5B Base and 7B and 32B Instruct. The harness used synthetic prompts. Timing data reflects this PC and these workloads.

| Engine | 1.5B | 7B | 32B | Valid rate comparisons |
| --- | ---: | ---: | ---: | ---: |
| Ollama 0.40.26 | 13 | 15 | 8 | 71 |
| LM Studio llmster 0.1.6-1, CUDA 2.89.0, CLI | 15 | 7 | 4 | 25 |

**62 requests, 96 of 96 available rates matched.** All 26 LM Studio Read values stayed unavailable because the feed provided no separate prefill timing. The two one-token replies, one on each engine, had no timed Write interval. Every recorded graph point and selected summary matched its source. The 7B Ollama graph resumed at 12 samples and advanced to 14 while the smaller model kept its own history.

- **Independent calculation.** The largest difference between Ollama's reported rate and the recalculation using API counts and durations was 0.00467 tok/s, within the precision of the native log. Read uses uncached prompt tokens divided by prefill seconds. Write uses output tokens after the first divided by timed generation seconds. For LM Studio, subtract time to first token from generation time. All measured LM Studio differences were below 0.000001 tok/s.
- **Direct CLI.** With `ollama run --verbose --keepalive 0s` and 32B, all 13 live Write intervals matched the native log. Final Read was 399.80 tok/s. Final Write was 36.14 tok/s for 1,501 output tokens, with one completed point after unload. The CLI printed 36.17 tok/s because it counted the first token too. With two Ollama models loaded, history paused and then resumed with the correct model. Reset cleared both summaries and all samples. The next completed request started at one.
- **LM Studio stress test.** An additional seven model loads produced five temporary HTTP 500 responses. The same listener stayed connected for all 17 events observed by a second independent listener, including four 32B completions. Sixteen timed Write rates matched. The single-token reply correctly had no Write value.
- **72B scope.** An earlier 0.6.2 preview check on the 72B model matched 263 live intervals and retained final Read 60.33 and Write 2.03 tok/s. That evidence belongs to the preview. The largest model rechecked with this R2 package was 32B.

## Original submission checklist and follow-up checks

The first three items record the pre-release checklist. The [privacy policy](PRIVACY.md) and [support guide](SUPPORT.md) were updated before publication. The Store now lists 0.6.2.0. The final item describes further checks that require a Store installation.

1. Verify the [public privacy policy](https://github.com/Etincelles-Inc/AI-token-meter/blob/main/docs/store/PRIVACY.md) and [support document](https://github.com/Etincelles-Inc/AI-token-meter/blob/main/docs/store/SUPPORT.md) reflect the [local policy](PRIVACY.md) and [local support text](SUPPORT.md). The public pages still had the earlier text at review. Update those pages before release. Use a [manual publishing hold](https://learn.microsoft.com/en-us/windows/apps/publish/publish-your-app/msix/manage-submission-options) if certification starts first.
2. Check **Pricing and availability**. The [US catalog](https://displaycatalog.mp.microsoft.com/v7.0/products?bigIds=9NPH99L94WFN&market=US&languages=en-us) showed the existing full x64 0.6.1.0 package at $1.99. A [second catalog response](https://storeedgefd.dsx.mp.microsoft.com/v9.0/products/9NPH99L94WFN?market=US&locale=en-US&deviceFamily=Windows.Desktop) flagged a trial while the trial SKU lacked Purchase and Browse actions. Verify **No free trial** in Partner Center against the existing plan. No pricing or entitlement changes are part of this build.
3. Save the R2 package, English listing, testing notes and capability explanation. Follow [Microsoft's update workflow](https://learn.microsoft.com/en-us/windows/apps/publish/publish-your-app/msix/publish-update-to-your-app-on-store) and confirm that the draft shows 0.6.2.0 as validated. Partner Center remains authoritative for certification, signing and rollout.
4. After delivery, verify an entitled customer's update, settings, offline launch and reinstall on a clean PC. Check an actual update offer on a Store-signed 0.6.2 installation when a later update is offered. A clean purchase, signed upgrade, mixed-monitor transitions, screen readers, the LM Studio desktop shell, vLLM and standalone llama.cpp were outside this live test.
