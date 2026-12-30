// Store MSIX only. Tk owns the HWND and polls the WinRT operation on its UI thread.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <roapi.h>
#include <shobjidl_core.h>
#include <winrt/Windows.ApplicationModel.h>
#include <winrt/Windows.Foundation.Collections.h>
#include <winrt/Windows.Services.Store.h>
#include <memory>

using namespace winrt::Windows::ApplicationModel;
using namespace winrt::Windows::Foundation;
using namespace winrt::Windows::Services::Store;

namespace {
struct Apartment {
    Apartment() { winrt::check_hresult(RoInitialize(RO_INIT_SINGLETHREADED)); }
    ~Apartment() { RoUninitialize(); }
};

struct Query {
    // Destroy both WinRT objects before balancing this thread's initialization.
    Apartment apartment;
    StoreContext context{nullptr};
    IAsyncOperation<Collections::IVectorView<StorePackageUpdate>> operation{nullptr};
    winrt::hstring family;
};
}

extern "C" __declspec(dllexport) void* __stdcall BeginUpdateCheck(HWND owner) noexcept {
    try {
        if (!owner || GetWindowThreadProcessId(owner, nullptr) != GetCurrentThreadId()) {
            return nullptr;
        }
        auto query = std::make_unique<Query>();
        auto package = Package::Current();
        if (package.IsDevelopmentMode() || package.SignatureKind() != PackageSignatureKind::Store) {
            return nullptr;
        }
        query->family = package.Id().FamilyName();
        query->context = StoreContext::GetDefault();
        winrt::check_hresult(query->context.as<IInitializeWithWindow>()->Initialize(owner));
        query->operation = query->context.GetAppAndOptionalStorePackageUpdatesAsync();
        return query.release();
    } catch (...) {
        return nullptr;
    }
}

// -1 unavailable, 0 no update, 1 update available, 2 in progress.
extern "C" __declspec(dllexport) int __stdcall PollUpdateCheck(void* handle) noexcept {
    auto query = static_cast<Query*>(handle);
    if (!query) return -1;
    try {
        auto status = query->operation.Status();
        if (status == AsyncStatus::Started) return 2;
        if (status != AsyncStatus::Completed) return -1;
        // Package identifies the installed package, not the offered version.
        for (auto const& update : query->operation.GetResults()) {
            auto package = update.Package();
            if (package && !package.IsOptional() && package.Id().FamilyName() == query->family) {
                return 1;
            }
        }
        return 0;
    } catch (...) {
        return -1;
    }
}

extern "C" __declspec(dllexport) void __stdcall EndUpdateCheck(void* handle) noexcept {
    std::unique_ptr<Query> query(static_cast<Query*>(handle));
    if (!query) return;
    try {
        if (query->operation.Status() == AsyncStatus::Started) query->operation.Cancel();
    } catch (...) {
        // Releasing an outstanding operation must not prevent the widget closing.
    }
}
