> Historical 0.4.0rc1 certification only. The selected 0.6.0.dev1 native-only MSIX design is documented in [MSIX-NATIVE-READINESS.md](MSIX-NATIVE-READINESS.md); earlier certification does not cover it.

# Microsoft Store preparation - 0.4.0rc1

The newer 0.5.0.dev1 automatic-setup prototype is separate and not covered by this certification. See [its integration and Store release gates](AUTOMATIC-SETUP.md).

Status: local Windows x64 candidate; not uploaded or published. The owner has not reserved the Store name. A test identity is deliberately separate and must never be submitted.

## Build

1. Run `powershell -File tools/build_windows.ps1` from the repository. This tests and builds the standalone EXE plus required runtime notices.
2. For a local developer package, run `.build-venv/Scripts/python.exe tools/build_store.py --test-identity`.
3. Reserve **Etincelles Token Meter** in Partner Center. Copy tools/store-identity.example.json to a private JSON file and replace its values with the exact Product identity fields using the keys `Name`, `Publisher`, and `PublisherDisplayName`. They correspond to Package/Identity/Name, Package/Identity/Publisher and the publisher display name, not an email or login.
4. Run `.build-venv/Scripts/python.exe tools/build_store.py --identity path/to/identity.json --version 0.4.0.0`. The builder rejects placeholders/test identity for submission, XML-escapes exact publisher values, and validates the manifest with the Windows SDK MakeAppx tool. Existing outputs are never overwritten.
5. Run the Windows App Certification Kit against the final identity package; review its report, not only its process exit code. Then review package, listing, privacy/support URLs, screenshots, age rating and price with the owner before uploading/publishing.

The Store package is unsigned for submission; Microsoft signs accepted MSIX packages during publishing. No certificate purchase or local trusted-certificate change is part of this workflow. Outside-Store installation of a packaged MSIX requires appropriate signing. Development registration of the unpacked test layout is different from customer installation.

The package targets Windows 10 version 2004 and later, **x64 only**. Runtime testing on this PC does not prove all supported Windows versions/hardware. A clean Windows 10/11 machine remains a release check. The app runs as the current user using `runFullTrust` for native Tk windows and local socket enumeration; it does not request administrator elevation. There is no background service, driver, model installer or paid AI service.

## Store behavior

- Windows owns install, update and uninstall. The app does not duplicate itself through its standalone installer while packaged.
- Packaged settings use the package's LocalState; existing standalone preferences remain separate.
- Start-at-login through the standalone shortcut is disabled for the MSIX edition. Do not advertise Store autostart until a Windows startup task is implemented and validated.
- Inference happens in the customer's existing engine. Automatic discovery does not launch or configure AI servers.
- Ollama/LM Studio need the local capture URL in a compatible client. Built-in chats bypassing it remain unobservable. Never market universal zero-configuration measurement.
- The existing MIT license remains. Runtime notices for Python, Tcl/Tk and PyInstaller accompany binary packages.

## Certification notes

The first local Windows App Certification Kit run completed (not partial) with a DPI warning and one **optional** blocked-executable-reference check failure. The latter found CreateProcessW plus strings CSi/CdB/cmd/reg/DNx inside the bundled one-file executable. These are static references, not evidence those programs ran. The packaged app's standalone installation/removal paths are guarded off; Windows discovery uses IP Helper APIs. Preserve and disclose the report rather than suppressing its checks. After adding the PerMonitorV2 executable manifest, the final full test-package certification run reported **OVERALL_RESULT=PASS, PARTIAL_RUN=FALSE**. DPI awareness passed. The optional blocked-executable-reference finding remains retained; it is not a required-check pass or a promise of Store approval.

## Remaining owner inputs and release gates

- Reserve the name and provide the three exact public identity fields.
- Review the actual package/listing and choose price/markets/age-rating answers.
- Provide approved, publicly hosted privacy and support URLs (draft privacy text is in STORE-LISTING.md).
- Review final certification findings and screenshots; test the final identity through Store/private-flight installation as available.
- Give explicit approval before uploading/publishing. No Store approval is claimed by local tests.

Official references: [manual MSIX packaging](https://learn.microsoft.com/en-us/windows/msix/desktop/desktop-to-uwp-manual-conversion), [package and signing requirements](https://learn.microsoft.com/en-us/windows/apps/publish/publish-your-app/msix/app-package-requirements), [Windows App Certification Kit](https://learn.microsoft.com/en-us/windows/uwp/debug-test-perf/windows-app-certification-kit).
