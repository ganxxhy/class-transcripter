// Ask the existing Explorer desktop to launch Estudio. Never fall back to a
// direct child process: Inno Setup's RedirectionGuard would be inherited again.
// Microsoft: https://learn.microsoft.com/windows/win32/shell/samples-execinexplorer
#include <windows.h>
// WIN32_LEAN_AND_MEAN excludes the COM declarations needed by exdisp.h.
#include <objbase.h>
#include <oleauto.h>
#include <exdisp.h>
#include <shldisp.h>
#include <shlobj.h>
#include <shlguid.h>
#include <servprov.h>
#include <shellapi.h>
#include <wrl/client.h>
#include <filesystem>
#include <string>

// shellapi.h aliases ShellExecute to ShellExecuteW in Unicode builds.
// IShellDispatch2 exposes the unqualified COM method, not the Win32 alias.
#ifdef ShellExecute
#undef ShellExecute
#endif

using Microsoft::WRL::ComPtr;

namespace {
struct Variant : VARIANT {
    Variant() { VariantInit(this); }
    explicit Variant(long number) : Variant() { vt = VT_I4; lVal = number; }
    explicit Variant(const wchar_t* text) : Variant() {
        vt = VT_BSTR;
        bstrVal = SysAllocString(text);
    }
    ~Variant() { VariantClear(this); }
    Variant(const Variant&) = delete;
    Variant& operator=(const Variant&) = delete;
};

HRESULT launch_from_desktop(const std::filesystem::path& exe, const std::wstring& arguments) {
    if (!GetShellWindow()) return HRESULT_FROM_WIN32(ERROR_NOT_FOUND);
    ComPtr<IShellWindows> windows;
    HRESULT hr = CoCreateInstance(CLSID_ShellWindows, nullptr, CLSCTX_LOCAL_SERVER,
                                  IID_PPV_ARGS(windows.GetAddressOf()));
    if (FAILED(hr)) return hr;

    Variant desktop(static_cast<long>(CSIDL_DESKTOP)), empty;
    long hwnd = 0;
    ComPtr<IDispatch> window;
    hr = windows->FindWindowSW(&desktop, &empty, SWC_DESKTOP, &hwnd,
                               SWFO_NEEDDISPATCH, window.GetAddressOf());
    if (FAILED(hr)) return hr;
    if (hr != S_OK || !window) return HRESULT_FROM_WIN32(ERROR_NOT_FOUND);

    ComPtr<IServiceProvider> provider;
    if (FAILED(hr = window.As(&provider))) return hr;
    ComPtr<IShellBrowser> browser;
    if (FAILED(hr = provider->QueryService(SID_STopLevelBrowser,
                                           IID_PPV_ARGS(browser.GetAddressOf())))) return hr;
    ComPtr<IShellView> view;
    if (FAILED(hr = browser->QueryActiveShellView(view.GetAddressOf()))) return hr;
    ComPtr<IDispatch> background;
    if (FAILED(hr = view->GetItemObject(SVGIO_BACKGROUND,
                                       IID_PPV_ARGS(background.GetAddressOf())))) return hr;
    ComPtr<IShellFolderViewDual> folder;
    if (FAILED(hr = background.As(&folder))) return hr;
    ComPtr<IDispatch> application;
    if (FAILED(hr = folder->get_Application(application.GetAddressOf()))) return hr;
    ComPtr<IShellDispatch2> shell;
    if (FAILED(hr = application.As(&shell))) return hr;

    Variant file(exe.c_str()), params(arguments.c_str()), directory(exe.parent_path().c_str());
    Variant operation(L"open"), show(static_cast<long>(SW_SHOWNORMAL));
    if (!file.bstrVal || !params.bstrVal || !directory.bstrVal || !operation.bstrVal)
        return E_OUTOFMEMORY;
    return shell->ShellExecute(file.bstrVal, params, directory, operation, show);
}

int run(const std::wstring& arguments) {
    // Use the sibling executable, never PATH or the current working directory.
    std::wstring module(32768, L'\0');
    const DWORD size = GetModuleFileNameW(nullptr, module.data(), static_cast<DWORD>(module.size()));
    if (!size || size >= module.size()) return 2;
    module.resize(size);
    const auto exe = std::filesystem::path(module).parent_path() / L"AgenteClases.exe";
    if (!std::filesystem::is_regular_file(exe)) return 3;
    const HRESULT init = CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED | COINIT_DISABLE_OLE1DDE);
    if (FAILED(init)) return 4;
    const HRESULT hr = launch_from_desktop(exe, arguments);
    CoUninitialize();
    return SUCCEEDED(hr) ? 0 : 5;
}
} // namespace

int WINAPI wWinMain(HINSTANCE, HINSTANCE, PWSTR, int) {
    int argc = 0;
    LPWSTR* argv = CommandLineToArgvW(GetCommandLineW(), &argc);
    if (!argv) return 1;
    const bool interactive = argc == 1;
    std::wstring arguments;
    int result = 1;
    try {
        if (interactive || (argc == 2 && std::wstring(argv[1]) == L"--silent")) {
            result = run(arguments);
        } else if (argc == 4 && std::wstring(argv[1]) == L"--smoke-whisper"
                   && std::wstring(argv[2]) == L"--data-dir") {
            const std::filesystem::path profile(argv[3]);
            // CI-only operation: no arbitrary executable or arbitrary app arguments.
            if (profile.is_absolute() && std::filesystem::is_regular_file(profile / L".installer-whisper-smoke")) {
                // The installer supplies an absolute Windows directory without a trailing separator.
                const std::wstring path = profile.lexically_normal().wstring();
                if (!path.empty() && path.back() != L'\\' && path.back() != L'/' && path.find(L'"') == std::wstring::npos) {
                    arguments = L"--smoke-whisper --data-dir \"" + path + L"\"";
                    result = run(arguments);
                }
            }
        }
    } catch (...) {
        result = 6;
    }
    LocalFree(argv);
    if (interactive && result != 0) {
        MessageBoxW(nullptr,
                    L"Estudio está instalado, pero no se pudo abrir automáticamente. "
                    L"Ábrelo desde el menú Inicio.",
                    L"Estudio", MB_OK | MB_ICONWARNING);
    }
    return result;
}
