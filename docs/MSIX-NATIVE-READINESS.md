# Etincelles Token Meter MSIX readiness

The current candidate is **0.6.1.0 x64**, an update to [the existing Store product](https://apps.microsoft.com/detail/9NPH99L94WFN). Review [0.6.1 validation](store/RELEASE-0.6.1.md) and [Partner Center text](store/LISTING-0.6.1.md). The local update rehearsal used Windows development registration. Microsoft controls Store certification, signing and customer updates.

## Original 0.6.0 decisions and historical status

Owner decision (2026-12-11): **US $1.99 base price, no free trial**. The owner also selected all available markets and delegated the recommended GitHub privacy/support pages. These choices are recorded; the private-audience submission and its specific revision still require approval in Partner Center. Earlier development-package observations remain historical.

The owner selected MSIX with Microsoft Store payments on 2026-12-10, superseding external activation. The intended release is a one-time paid Store download, with Microsoft hosting/signing/updates and Store-managed purchase licensing. No separate checkout or activation backend is planned. The development executable remains unlocked. On 2026-12-11 an unsigned 0.6.0.0 x64 candidate was built for reserved Store product 9NPH99L94WFN, with exact manifest identity and Windows-computed package family verified. Price and Store purchase/licence validation remain pending. Nothing is submitted or published. See [purchase-test preparation](store/PURCHASE-TESTING.md).

## Automatic setup and removal

After one-time consent, Auto finds accessible native metrics/events and follows supported Windows Ollama desktop timing logs. The app starts no capture proxy, supplies no capture URL, rewrites no AI client addresses/shortcuts/environment variables, and never starts/stops/restarts an inference engine. This removes external cleanup dependencies rather than relying on an unavailable MSIX uninstall callback.

| Feed | Automatic connection | Remaining limits |
| --- | --- | --- |
| vLLM / llama.cpp metrics | Discover accessible endpoints and models | Metrics must already be exposed; no automatic engine restart/configuration |
| LM Studio | Find installed CLI and subscribe on the discovered explicit port | Native Write only; actual CLI/runtime compatibility varies |
| Ollama Windows desktop | Read existing supported native timing lines; bind to the actual Ollama PID/listener | Validated on installed 0.40.21 C++ runner logging. Model not identified. Logs/runners without native timing remain unavailable |
| Other engines / protected setups | Native timing where supported; explicit authorized credentials if required | No universal interception or automatic credential extraction |

Ollama rates are copied from native runner timing, not divided by widget polling time. They can differ from API-response rates, including first-token accounting. Read and Write represent latest independent phases; the app does not invent per-model attribution or aggregate multiple requests into one claimed speed.

All settings remain in package LocalState, ignoring external-home overrides. Windows removes that state with the package. No helper/service/driver/task is installed outside MSIX. Owned LM Studio statistics subscribers and their descendants are assigned to a kill-on-close Windows Job before their first instruction; existing engines are never assigned to it. Imported external recovery records cannot make an MSIX edition edit other applications.

## Historical local evidence for 0.6.0

See [VALIDATION.md](VALIDATION.md) for automated, packaged timing and removal results. A development test identity was registered without changing certificate trust. The actual app was activated through Windows. Removal was synchronized to an active direct Ollama stream, which completed after the removal API began. Ollama's PID and Claude's engine stayed healthy, existing client configuration fingerprints matched, meter instances disappeared and Windows removed package LocalState.

These are development-registration/current-PC checks, not a Microsoft Store-signed installation or final-identity certification. The 0.6.0 release resolved the earlier capture failure: actual dark/light windows, activity/idle displays, settings and keyboard focus/activation were inspected successfully. Screen-reader, multiple-monitor DPI and clean-device coverage remain unverified. Native LM Studio parsing and Windows subscriber lifetime are tested; a real LM Studio MSIX/runtime end-to-end check remains open.

## Original 0.6.0 checklist at the time of local validation

- Identity preparation complete: the supplied public identity is saved in tools/store-identity.json and built into the unsigned 0.6.0.0 candidate. The final 0.6.0 source / 0.6.0.0 MSIX replaces that earlier development payload. All 161 tests pass; 213 final-package block hashes and manifest/assets/notices verify. Full current-kit WACK is PASS with zero required failures and one retained optional finding. Current-PC visual checks pass. Store delivery/production licensing and Microsoft certification remain untested. Development test identities stay blocked from submission.
- Configure the real Store product as a paid app, choose the owner-approved base price/markets/trial policy, and validate purchase, licence, reinstall and offline behavior on an associated package. No third-party activation declaration is planned. See [ACTIVATION.md](ACTIVATION.md).
- Approve public privacy/support URLs and final listing content. Microsoft handles checkout and hosts/signs the MSIX; no publisher checkout service, installer hosting or installer-signing certificate is required for this route.
- Validate the final identity on a clean Windows 10/11 machine through Store/private-flight delivery; test actual supported clients/runtime versions, UI/accessibility, update/removal and payment/refund handling. Obtain fresh certification and owner approval of the exact revision before publication. Earlier MSIX WACK/EXE tests do not certify this revision.

References: [MSIX distribution benefits](https://learn.microsoft.com/en-us/windows/apps/distribute-through-store/how-to-distribute-your-win32-app-through-microsoft-store), [Microsoft Store pricing](https://learn.microsoft.com/en-us/windows/apps/publish/publish-your-app/msix/price-and-availability), [MSIX uninstall restrictions](https://learn.microsoft.com/en-us/uwp/schemas/appxpackage/uapmanifestschema/element-desktop6-uninstallactions), [Ollama logs](https://docs.ollama.com/troubleshooting).
