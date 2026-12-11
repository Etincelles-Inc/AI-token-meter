> Archived route: on 2026-12-10 the owner selected MSIX with Etincelles activation instead. This installer and its tests are retained; its signing/installer-hosting requirements do not apply to the selected MSIX route. See [current readiness](MSIX-NATIVE-READINESS.md).

# Traditional Microsoft Store installer - 0.5.0.dev2

The owner approved traditional EXE-installer distribution on 2026-12-10 to support restoration of external AI connections during uninstall. This is a local unsigned development candidate, not an uploaded or customer-approved release. The older [MSIX candidate](STORE-READINESS.md) remains separate; its native-only guard is retained.

## Customer lifecycle

- The offline x64 payload installs for the current user under `%LOCALAPPDATA%/Programs/Etincelles Token Meter`. No administrator service, driver, scheduled task, AI engine or model is installed. Windows Settings receives a normal per-user uninstall entry.
- First-run automatic setup still requires one explicit choice. Only the supported integrations in [AUTOMATIC-SETUP.md](AUTOMATIC-SETUP.md) are changed. Running inference engines are not restarted.
- Preferences and the URL/hash-only recovery journal use `%LOCALAPPDATA%/Etincelles/TokenMeter/Settings`, isolated from portable/MSIX preferences. Installer-managed paths ignore inherited development-home overrides.
- Uninstall first writes a removal marker, signals only this installation's meter instances, restores future client routing, and waits for captured requests to finish. Only exact-path meter processes are awaited; the app does not terminate inference engines or unrelated apps.
- The uninstaller invokes its installed cleanup command synchronously **before deleting the payload**. Cold recovery reads the journal even if the meter previously crashed. If settings are ambiguous, restoration fails, or an instance has not released its connection, removal aborts and preserves the executable/recovery records. A bounded failure is reported rather than a false success.
- Updates run the same restoration/shutdown phase before replacing files and retain the saved automatic-setup choice. A removal marker prevents a new instance from changing AI settings during removal/update.
- Only fixed owned payload/settings files and an owned Start-menu shortcut are removed. Unrelated files and independently overridden client URLs are preserved. There is no recursive customer-data deletion. The shared integration coordination lock may remain; it contains no prompts, keys or connection data.
- Successful removal through the uninstaller covers supported integrations. Direct manual deletion of the installation, a damaged disk, or manually destroying the recovery journal cannot provide that guarantee. Other clients and advanced YAML are not silently modified.

## Build and review

Build the cleanup-capable Windows payload, then run `python -m tools.build_installer --compiler <verified-makensis.exe> --payload <payload-folder> --output <new-setup.exe>`. Existing output artifacts are never overwritten. The builder rejects an executable whose version differs from current source.

Use `--test-only` for validation: it installs as **Etincelles Token Meter Test**, uses a separate registry/settings identity, and limits automatic edits to its private integration-home fixture. Test packages must never be submitted. Source tests and live integration results are recorded in [VALIDATION.md](VALIDATION.md).

The installer supports `/S` for silent installation/removal, as required by Store EXE submissions. It contains the entire application; it does not download additional payloads. Signing and publication are separate release steps. NSIS is a build-time tool; its license accompanies the development installer artifacts.

## Remaining release gates

1. Sign the installer, generated uninstaller and every bundled PE payload with a trusted publisher certificate and timestamp. A one-file wrapper does not exempt embedded DLL/PYD files from the Store's signature requirements. No certificate was purchased or private key requested during this work.
2. Provide an immutable, versioned HTTPS installer URL on owner-approved hosting; maintain updates through new versioned submissions. Traditional EXE submissions do not inherit MSIX's free signing, hosting and automatic update delivery.
3. Reserve/confirm the app listing, finalize paid-app commerce, and approve public support/privacy URLs. Traditional paid-app pricing can involve in-app payment; do not assume it behaves like an MSIX upfront purchase.
4. Test on a clean Windows 10/11 account, with a live supported IDE/client (including its config reload), real distinct-version updates, active requests, cancellation/failure, crash recovery and removal. Current-PC tests do not establish every client, OS version or engine combination.
5. Review the signed exact revision and Store certification results, then obtain explicit upload/publication approval. Earlier MSIX WACK results do not certify this installer.

Microsoft references: [EXE/MSI requirements](https://learn.microsoft.com/en-us/windows/apps/publish/publish-your-app/msi/app-package-requirements), [package upload and silent switches](https://learn.microsoft.com/en-us/windows/apps/publish/publish-your-app/msi/upload-app-packages), [EXE/MSI pricing](https://learn.microsoft.com/en-us/windows/apps/publish/publish-your-app/msi/set-app-pricing), [restricted MSIX uninstall actions](https://learn.microsoft.com/en-us/uwp/schemas/appxpackage/uapmanifestschema/element-desktop6-uninstallactions).
