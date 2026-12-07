import SwiftUI
import WebKit

@main
struct NasimApp: App {
    var body: some Scene { WindowGroup { CompanionView() } }
}

private struct CompanionView: UIViewRepresentable {
    final class Navigation: NSObject, WKNavigationDelegate {
        let webRoot = Bundle.main.bundleURL.appendingPathComponent("Web", isDirectory: true)
        func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                     decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
            guard let url = action.request.url, url.isFileURL,
                  url.standardizedFileURL.path.hasPrefix(webRoot.path + "/") else {
                decisionHandler(.cancel)
                return
            }
            decisionHandler(.allow)
        }
    }
    func makeCoordinator() -> Navigation { Navigation() }
    func makeUIView(context: Context) -> WKWebView {
        let browser = WKWebView()
        browser.navigationDelegate = context.coordinator
        let root = context.coordinator.webRoot
        browser.loadFileURL(root.appendingPathComponent("companion/index.html"), allowingReadAccessTo: root)
        return browser
    }
    func updateUIView(_ view: WKWebView, context: Context) {}
}
