# Etincelles Token Meter 0.6.0 - local release validation

Date: 2026-12-11. Source/executable version **0.6.0**; MSIX version **0.6.0.0**, x64, reserved Store product **9NPH99L94WFN**. Owner-approved US base price **$1.99**, **no trial**. Those are recorded choices, not live Partner Center settings.

## Completed checks

- All **161 automated tests pass** on this Windows PC. Source maps before/after release edits show 52 programming files with **zero reduced or removed connections**. Shared portable/installer paths are preserved. GitHub CI now installs declared dependencies before running tests.
- Fresh executable/MSIX built from release source. Exact Name/Publisher/PublisherDisplayName and Windows package family match the supplied Partner Center identity. All **213 package block hashes**, x64 payload, assets, native-only marker and license/notices verify; tested layout files still match the MSIX after certification.
- Full Windows App Certification Kit **10.0.26100.9457** run against the actual registered final identity: **OVERALL_RESULT=PASS, PARTIAL_RUN=FALSE**, 24 tests, **zero required failures**. Local WACK is preparation for Microsoft review, not Microsoft certification.
- One **optional Blocked executables FAIL** is retained: bundled executable references CreateProcessW and the strings CSi/CdB/cmd/DNx/reg. These are static findings, not evidence those programs executed. Process creation is used for owned native statistics subscriptions; Store install/uninstall and external-edit guards remain enforced. No check was suppressed. Raw report is retained privately; its SHA256 is recorded below.
- Actual registered release window inspected in light and automatic desktop/neon dark appearance. Rounded borderless shape, logo, dials, numeric labels, connection status and settings were visible without observed clipping at the current display setup. Disabled MSIX capture/install/remove/startup controls were observed.
- Tab/Shift+Tab focus and Enter activation of Engine / model worked. A Tk accessibility text tree was unavailable through the inspection helper: keyboard checks do **not** establish screen-reader compatibility.
- Seven direct requests to an already-installed small Ollama model completed without a capture proxy or engine/model/port/GPU selection in the meter. Numeric sampling captured 18 of 30 samples with both native rates. The visible app showed Read **201.8** / Write **272.4 tok/s** during one request and **0.0 / 0.0** after idle. Model attribution remained honestly unavailable. These measurements validate activity display, not hardware performance claims.
- Only the temporary test model was loaded/unloaded. No existing inference engine or Windows appearance setting was changed. The owned temporary package was closed and its development registration removed. No certificate trust changes were made.

## Files and checksums

Final candidate: `dist/release-0.6.0/msix/EtincellesTokenMeter-0.6.0.0-x64-STORE.msix`.

- MSIX SHA256: `8edcdc5944916d737b5ab7c8ba250d17225b19f58af4816889e8d42efdf3de4b`.
- Executable SHA256: `bff25f651e79187b29b94f4c367ba281f603786c230d363da7b2e1fa549c5279`.
- Full retained WACK XML SHA256: `4d96a6d22789ee3ddd3ca32aad1a6b822f1c849979773fc1f341f2601cd1b872`.

The earlier 0.6.0.dev1 candidate has the same MSIX version but a different payload/hash. It was never submitted. Use only this final hash for the next approved upload; preserve earlier artifacts as historical evidence.

## Remaining coverage and Store gates

Microsoft Store signing/delivery, real paid checkout, account/offline licence behavior, reinstall/update/removal through Store delivery, screen-reader and multiple-monitor DPI behavior, clean Windows device tests and real LM Studio native-event end-to-end verification are pending. No custom runtime licence/trial gate exists. Keep trials disabled. Source remains MIT licensed; no instant refund lockout or universal AI monitoring is claimed.

No Store package was uploaded, no Partner Center price/markets/audience setting changed, and no payment was made. The next step is owner-reviewed private-audience submission for controlled Store testing; all available markets are owner-approved, recommended GitHub privacy/support pages and the current listing are prepared, and the exact submission still needs approval. See [purchase testing](PURCHASE-TESTING.md). Public release remains gated.

CI follow-up: GitHub Windows runners expose TEMP with an 8.3 alias. Three normal-path test fixtures now resolve their owned temporary roots before checking identity/restoration. No production path/redirection guard or runtime file changed. The final four-platform job results are checked before tagging the release.
