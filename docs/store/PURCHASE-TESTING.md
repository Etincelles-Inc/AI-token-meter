# Microsoft Store purchase-test preparation

Prepared 2026-12-11 for owner review. **Not submitted, published or purchased.** No Partner Center settings were changed. This is an upfront paid download, without add-ons, subscriptions or external activation. Package version 0.6.0.0 now contains release executable 0.6.0; it is a Store submission candidate. See [final local certification and visual results](RELEASE-0.6.0.md).

## Product and candidate

| Field | Exact value |
| --- | --- |
| Reserved name | Etincelles Token Meter |
| Identity Name | EtincellesInc.EtincellesTokenMeter |
| Publisher | CN=2CCA0E5D-2392-455B-BD57-352D2ADC1CBD |
| PublisherDisplayName | Etincelles Inc |
| Package family (Windows-verified) | EtincellesInc.EtincellesTokenMeter_3fvk8m44qmwp2 |
| Store ID | 9NPH99L94WFN |
| Package version / architecture | 0.6.0.0 / x64 |
| Candidate filename | EtincellesTokenMeter-0.6.0.0-x64-STORE.msix |
| Candidate SHA256 | 8edcdc5944916d737b5ab7c8ba250d17225b19f58af4816889e8d42efdf3de4b |

Public identity: [tools/store-identity.json](../../tools/store-identity.json). Local output: `dist/release-0.6.0/msix/`. The STORE suffix means real identity, not certification. The candidate is unsigned as expected for Store submission; Microsoft signs accepted MSIX packages. Do not ask customers to trust a test certificate or sideload this unsigned candidate. The Store ID is supporting product metadata, not a manifest identity attribute or activation secret.

[Public product link](https://apps.microsoft.com/detail/9NPH99L94WFN) may not work until the Store listing is available. For a private audience use the authenticated link supplied by Partner Center, rather than assuming this public URL works.

## Locally completed

MakeAppx validation, exact manifest identity, Windows-computed family, x64 executable, 213 block hashes, logo dimensions, native-only marker and license/notices passed. All 161 source tests pass. Full WACK on the final registered identity/payload reports PASS, PARTIAL_RUN=FALSE, zero required failures and one optional static-reference finding. Dark/light, native activity/idle, settings and keyboard checks passed on this PC. Seven direct native requests completed and only the temporary test model was unloaded. The temporary real-identity development registration was removed to avoid conflicts with future Store delivery. These results are not a Store purchase or Microsoft certification.

## Decisions required before a test submission

- Owner approved **US $1.99 base price with no free trial** on 2026-12-11. The owner selected **all available markets**. This records the decision; Partner Center has not been changed.
- **No free trial** is owner-approved. Trial detection/expiry is not implemented; leave trial options disabled.
- Recommended public privacy/support pages and a [current listing draft](LISTING-0.6.0.md) are prepared. Owner reviews final listing, screenshots, runFullTrust declaration, age-rating answers and this exact submission. Local certification and current-PC visual/keyboard checks are complete. Screen-reader, multiple-monitor DPI, native LM Studio end-to-end and clean-machine/runtime checks remain open; see [readiness](../MSIX-NATIVE-READINESS.md).
- Owner supplies tester Microsoft accounts privately in Partner Center and approves a restricted test submission. No tester email or payment details belong in this repository.

## Restricted first Store delivery (after approval)

1. Open the reserved product's first submission. Select **Private audience** under Pricing and availability, with a known user group containing the testers' personal Microsoft accounts. A company Partner Center account is fine; testers must use personal Microsoft accounts in the Store, not work/school Entra accounts.
2. Confirm the owner-approved paid price, selected markets and no trial. Leave automatic public release disabled. A hidden public listing is not the same as a private audience. Once first submitted to Public audience, the product cannot later return to Private audience.
3. Upload the verified MSIX candidate to Packages only after the owner approves that step. Resolve validation issues without changing identity. Complete the submission requirements and obtain explicit approval before submitting for certification/private publication.
4. After certification and private publication, use the authenticated audience link provided by Partner Center. Private testers pay the configured price: this is **a real purchase**, not a free sandbox. Each tester must approve the charge themselves. Promo/free acquisition is a separate entitlement test and does not prove the paid checkout path.
5. Download and activate through Microsoft Store on the PC. Do not development-register the real identity first; that is not Store purchase proof. Record installed package family, version, architecture and Store signing/trust results. Do not copy private order numbers, credentials or payment data into results.
6. Package flights are for subsequent test updates after the initial Store submission. A flight alone does not create an initial paid entitlement. Keep public release gated until results and the exact revision are approved.

## Test matrix (all Store rows pending)

| Test | Procedure / expected evidence |
| --- | --- |
| New eligible tester | Store shows the approved price; cancel checkout first and verify no acquisition/charge; then tester explicitly authorizes purchase, receives Store confirmation and installs the correct version. |
| Outside private audience | With a separate non-member account, confirm the private listing cannot be acquired. Do not infer custom app-side DRM from this Store restriction. |
| Basic operation | First launch shows consent; accepting Auto finds a supported existing feed without engine/model/port selection. Generate through the existing AI client, check native rates and five-second idle zeroing. Missing metrics remain honestly unavailable. |
| Purchased reinstall | Remove through Windows, reacquire via the same purchasing account without a second purchase, confirm first-run settings behavior and native detection. |
| Offline | After successful online acquisition/launch, disconnect internet while retaining local AI access; restart and verify local monitoring. Reconnect and verify recovery. Record actual cached Store behavior. |
| Store/account interruption | Check app behavior with temporary Store/network errors. Account switching does not necessarily revoke cached device licences; record actual behavior without promising instant denial. |
| Update | Deliver a separately built higher-version flight after its approval; verify update and settings retention without a second charge or AI configuration changes. Current candidate alone cannot prove upgrades. |
| Removal during inference | Remove the Store-delivered app while a direct AI request is active; confirm the AI finishes, existing services/configuration remain, meter/subscribers exit and package settings disappear. Earlier development-identity evidence is not a substitute. |
| Refund/revocation | Only with separate tester/owner authorization, use Microsoft's supported refund process and record actual Store entitlement behavior. No promise of immediate runtime lockout: this candidate has no custom licence gate. |
| Clean Windows device | Test the Store-signed x64 build on clean supported Windows configurations without Python/developer tools, and review display scaling, keyboard access and both themes. |

## Licence scope

The Store performs the upfront sale and acquisition. **This candidate does not call StoreContext or enforce its own licence gate.** That is distinct from the Store's acquisition controls. Do not advertise trial enforcement, instant refund lockout or protection against a separately copied unlocked executable. No checkout backend, keys or production bypass has been added. If an app-side gate is later required, implement Windows.Services.Store with cached/offline/error handling and validate using an actual Store-acquired licence before claiming it works.

## Result record

Use [PURCHASE-TEST-RESULTS.template.json](PURCHASE-TEST-RESULTS.template.json), leaving unrun cases pending. Save private evidence separately. Record package hash/version, OS build, test timestamps and non-sensitive outcomes; never record billing data. Owner reviews the completed evidence and exact revision before public release.

## References

- [Microsoft: MSIX package/signing requirements](https://learn.microsoft.com/en-us/windows/apps/publish/publish-your-app/msix/app-package-requirements)
- [Microsoft: pricing and availability](https://learn.microsoft.com/en-us/windows/apps/publish/publish-your-app/msix/price-and-availability)
- [Microsoft: private audience and paid acquisition](https://learn.microsoft.com/en-us/windows/apps/publish/publish-your-app/msix/visibility-options)
- [Microsoft: Store licence/testing and desktop API guidance](https://learn.microsoft.com/en-us/windows/uwp/monetize/in-app-purchases-and-trials)
