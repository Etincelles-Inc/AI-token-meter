# Etincelles Token Meter 0.6.1 · Microsoft Store release review

**Local decision — ready for Partner Center validation.** The candidate passed the full local Windows App Certification Kit and the registered update rehearsal. Microsoft has yet to review, sign or deliver this version. No upload, purchase, release tag or publication was made during this review.

Reviewed 26 December 2026 UTC. Update the [existing product 9NPH99L94WFN](https://apps.microsoft.com/detail/9NPH99L94WFN). See [Partner Center copy and checklist](LISTING-0.6.1.md) for the English listing, screenshot order, capability request and tester instructions.

## What to upload

| Item | Verified value |
| --- | --- |
| Package | EtincellesTokenMeter-0.6.1.0-x64-STORE.msix |
| Size | 13,257,339 bytes |
| SHA-256 | 1f948b96a43ed050b3fca060052a1f6850db3119bd6dd969bd0cfd27b97def1d |
| Package family | EtincellesInc.EtincellesTokenMeter_3fvk8m44qmwp2 |
| Publisher | Etincelles Inc |
| Platform | Windows Desktop x64, minimum 10.0.19041.0 |
| Update | 0.6.0.0 to 0.6.1.0 |
| Capability | runFullTrust, unchanged |
| Signing | Unsigned Store upload for Microsoft signing |
| Executable SHA-256 | 9bdd2186f43ef51ee80b4da0440c349c3c2d282531734a34da1a7945d734822f |

Upload only the MSIX from dist/release-0.6.1/final-assets under Packages. The PNGs go in the English desktop listing. Distribute the app to customers via the Store. The unsigned MSIX is for Partner Center.

## Changes in this version

- The two live dials now have separate session summaries. The three-dot menu switches both between Peak and Average without clearing observations. Peak is the default. The local preference survives restart.
- Each graph retains its last 60 eligible readings. Hover shows the value. The arithmetic mean and peak include earlier readings in the same session. Reset session clears all sources. Closing the widget discards history.
- The app separates up to 24 recent sources by engine, address and reported model. Ollama logs can omit the model name. Reset between model comparisons in that case. Read and Write update independently, so their sample counts can differ.
- Idle placeholders, prior run averages and repeated refreshes do not add samples. For the tested Ollama and LM Studio feeds, one output token has no elapsed decode interval and contributes no Write reading. The graphs represent observed readings. Multiple completions between polls can be combined or only the latest observed.
- The Store edition uses native feeds with clearer guidance for unavailable timings. It starts no capture proxy and does not change client URLs or engine settings. Timing and model details stay in memory. The meter creates no prompt or output history.
- The widget adjusts its graph labels, status text and dial layout for display scaling and limited vertical space. The portable edition keeps its separate integration options.

## Release checks

| Check | Observation |
| --- | --- |
| Source | Working tree based on a0d2620ce78b4db31bc8888d7f24ebca3f154e80. The candidate includes local changes. All 68 recorded build and test inputs rechecked by SHA-256. |
| Dependency review | Before and after each code pass, 54 programming files mapped. No file or incoming or outgoing dependency was lost. |
| Windows 11 x64 | 195 of 195 passed on Python 3.10.22 and again on 3.13.5. |
| Ubuntu under WSL | On each of Python 3.10.22 and 3.13.18, 184 passed and 11 Windows-only tests skipped. These four test runs were local. |
| Package | Windows SDK MakeAppx validated the package. All 214 block hashes across eight files and the archive checksums matched. The manifest changed only in version. The embedded app reports 0.6.1 and uses asInvoker and PerMonitorV2. The package includes the native-only marker, logos, license and notices. |
| Update | Registered the unpacked original and final packages under the same product identity. Both launched. The previous settings survived byte for byte before first launch of 0.6.1. New settings defaulted to Peak. |
| Layout | Instrumented layout checks at 10 scales from 100% through 225% and eight screen/scale combinations found no measured overlaps or out-of-bounds labels. Five scales passed hover, reset, appearance, average and Store control checks. Actual captures used 125% scaling. |
| Screenshots | Four real app captures at 660 × 695 pixels. Each desktop PNG has an identical centered app region on a transparent 1366 × 768 canvas. No desktop or simulated readings. |
| Cleanup | Test registration and package data removed. Existing preview installs and saved preview preferences preserved. The temporary LM Studio instance was shut down after testing. The original Ollama service stayed up. All three original model files verified by SHA-256 after detaching temporary links. |

### Windows App Certification Kit

**Overall PASS** on Windows 11 Pro using kit 10.0.26100.9457. The complete run had 13 required passes, 10 optional passes and one optional failure. The raw report is retained privately. Its SHA-256 is 370e99cf5802272c0d35719dd5e9278ee63788977cb8bedcd43cbd7cc30410cf.

**Optional finding — Blocked executables.** The scan detected CreateProcessW and the strings CSi, CdB, cmd, DNx and reg in the bundled executable. The same references appeared in the prior 0.6.0 review. Static references alone do not establish that these tools executed. Process creation supports the installed LM Studio CLI statistics subscriber. The app runs as the current user. The subscriber stopped when the widget closed and its independent inference server remained responsive. No check was disabled or bypassed. Microsoft can still request clarification during certification.

## Timing evidence

We exercised the registered final Windows app on an RTX 4090 with the same three Qwen2.5-Coder Q4_K_M model files in both engines. The 1.5B model was Base and the other two were Instruct. The table gives arithmetic means and peaks of eligible native readings, rounded to one decimal in tokens per second.

| Engine | Model | Requests | Read count | Read mean | Write count | Write mean | Write peak |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Ollama | 1.5B | 16 | 16 | 8,359.8 | 16 | 241.8 | 369.9 |
| Ollama | 7B | 14 | 14 | 3,229.4 | 14 | 121.9 | 147.6 |
| Ollama | 32B | 10 | 10 | 997.0 | 9 | 37.7 | 39.2 |
| LM Studio | 1.5B | 10 | — | — | 9 | 196.8 | 285.1 |
| LM Studio | 7B | 10 | — | — | 9 | 121.4 | 150.3 |
| LM Studio | 32B | 10 | — | — | 9 | 8.4 | 9.2 |

The 70 requests yielded 40 usable Read measurements and 66 Write measurements. Four one-token replies were excluded from Write. Selected window captures confirmed actual counts, values, summaries, recovery after a short reply and retained idle history. We also replayed the recorded numeric fields through the final executable's packaged modules using reconstructed event and log records. Every eligible value, graph count, duplicate check, peak and average matched the calculation.

- **Ollama 0.40.22** — We compared the runner's native rates against uncached prompt tokens divided by prompt time and output token intervals divided by evaluation time. The largest absolute difference was under 0.005 tok/s in both phases, consistent with two-decimal native log rates. An API that counts all output tokens can show a different value for short replies.
- **LM Studio** — We used an isolated local llmster 0.1.6-1 instance with the CUDA 2.89.0 runtime and the installed test CLI. Write agreed to floating-point precision with output token intervals divided by elapsed generation time after the first token. The events supplied no isolated prefill time. Read correctly remained unavailable.
- **Additional replay** — A separate earlier 120-request data set passed against the packaged modules with 102 Write matches, 54 Read matches, 18 excluded short replies and 21 cache checks. These are separate from the 70 new requests.

This checks the meter against engine-reported timing, including rounding. It does not establish absolute hardware speed or a ranking between engines. Workloads and GPU offload differed, especially for the 32B model. The tests used LM Studio's local headless runtime and CLI. The interactive LM Studio desktop application was outside that test.

## Before and after submission

1. Review the inherited pricing and availability. The [US Store catalog](https://displaycatalog.mp.microsoft.com/v7.0/products?bigIds=9NPH99L94WFN&market=US&languages=en-us) showed the existing x64 0.6.0.0 full package at $1.99. A [second public catalog response](https://storeedgefd.dsx.mp.microsoft.com/v9.0/products/9NPH99L94WFN?market=US&locale=en-US&deviceFamily=Windows.Desktop) flagged a trial. The trial SKU lacked Purchase and Browse actions. These fields do not confirm that a customer can start a trial. Check **No free trial** against the approved plan. No new licensing or trial enforcement was added.
2. Confirm the x64 desktop package, listing, support contacts, privacy policy, runFullTrust explanation and publishing choice in Partner Center. Microsoft performs final package acceptance, certification, signing and rollout.
3. After Store delivery, confirm that an entitled account can update from 0.6.0 without another purchase, retains settings, displays new measurements and can reinstall. A clean Windows device, signed delivery, account and offline licensing, mixed-monitor transitions and screen-reader behavior remain unverified. No new end-to-end vLLM or standalone llama.cpp run is claimed here.

The exact working files for this candidate are preserved locally in a source snapshot. The public GitHub branch was left untouched.
