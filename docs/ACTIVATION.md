# Microsoft Store purchase and licensing plan

Owner decision (2026-12-11): **US $1.99 base price, no free trial**. The owner also selected all available markets and delegated the recommended GitHub privacy/support pages. These choices are recorded; the private-audience submission and its specific revision still require approval in Partner Center. Earlier development-package observations remain historical.

On 2026-12-10 the owner selected Microsoft payments, superseding the earlier external-checkout activation proposal. The intended release is a **one-time paid MSIX app purchased before download**. Microsoft handles the purchase through the Store; the plan no longer requires an Etincelles payment provider, checkout service, webhook system or custom activation keys.

## Current state

The 0.6.0.dev1 executable remains unlocked. On 2026-12-11 an unsigned x64 MSIX candidate (package version 0.6.0.0) was built with the reserved product identity for Store ID 9NPH99L94WFN; see [purchase testing](store/PURCHASE-TESTING.md). The earlier test-identity packages remain separate and cannot be submitted. No live price, purchase, trial or production licence validation has been configured/tested. Billing and app-side licence enforcement are not verified. No Store account or publication settings were changed.

## Release configuration

- Reserved product confirmed from the owner-supplied Product identity page. Public identifiers are in [store-identity.json](../tools/store-identity.json); the built manifest and Windows-computed package family match. Partner Center upload and Store delivery remain pending.
- Choose a paid base price in Pricing and availability, within the owner's earlier $1-$3 target. The exact price, markets and any trial still require the owner's decision; no trial or subscription is assumed.
- Use Microsoft Store commerce for the app purchase. Do not declare a third-party activation purchase, ask users for an external licence key or send them to a separate payment website.
- Test purchase, reinstall and account/offline licence behavior using an associated Store/private-flight build. A development registration is not proof of a valid paid licence.

## App-side licence verification, if added

Use the supported Windows.Services.Store StoreContext API, including GetAppLicenseAsync and licence-change notifications. The API returns Store-cached licence state offline. Distinguish a confirmed inactive/trial entitlement from a temporary API failure; do not implement a paid-forever flag in ordinary settings. Keep any licence checks independent of inference credentials, client configuration and native-monitoring cleanup. Confirm Desktop Bridge/window initialization requirements for any Store UI.

No licence-check code was added with this payment-plan update. If a runtime gate is implemented, validate it against the real product, valid/unlicensed accounts, reinstall, offline operation and interrupted Store access before release. Never use a production bypass merely to make development tests pass.

## Distribution and approval

Microsoft hosts, signs and updates the submitted MSIX. The publisher does not need its own installer-hosting service or installer-signing certificate for this route. Public privacy/support pages and the final listing still need approval. The published commission applies when using Microsoft commerce; no external processor is selected.

No payment was collected, account connected, live pricing changed, package uploaded or app published. Existing native-monitoring and removal evidence remains unchanged; final Store-associated validation and exact-revision owner approval remain release gates.

References: [paid app pricing](https://learn.microsoft.com/en-us/windows/apps/publish/publish-your-app/msix/price-and-availability), [GetAppLicenseAsync and cached licences](https://learn.microsoft.com/en-us/uwp/api/windows.services.store.storecontext.getapplicenseasync), [desktop/Store API guidance](https://learn.microsoft.com/en-us/windows/uwp/monetize/in-app-purchases-and-trials).
