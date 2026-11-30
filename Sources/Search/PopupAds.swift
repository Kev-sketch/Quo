import Foundation
import WebKit

// Pop-up ads that ride on your click (Settings › Blocking › Block pop-up
// ads on clicks, on unless turned off).
//
// A page may open one window for a click (PopupGesture.swift), and some
// sites spend it on an ad: you click a link, and a script opens
// some other site in a new tab while the link goes where it said, or the
// page hands you the link in a new tab and swaps itself for the ad behind
// it (a "tab-under"). The click is real, so the one-window rule lets them
// through, and WebKit's content blockers can't see a window at all, so a
// filter list's $popup rules never applied. Quo judges the window itself:
//
// - a window to a site a filter list you use names as a pop-up ad server
//   (its `||site^$popup` rules), for any click;
// - a script's window to a third site, neither the page's nor the link's,
//   opened as you clicked a link: the link was what you wanted;
// - a script's window to another site from a click on nothing a click is
//   meant for (plain text, a picture, an empty stretch of page), or on an
//   invisible layer laid over the whole page to catch the first click;
// - and the tab-under: the page sending itself to another site by script,
//   in the few seconds after your click opened a tab.
//
// A link's own new tab (target="_blank") is never judged, nor a window the
// page sizes (a sign-in, a share sheet, a call), nor anything the page
// opens to its own site. What's stopped is kept in the tab's sign beside
// its title (BlockedPopups.swift), a click from opening anyway, so a wrong
// guess costs one click. And the click isn't spent on the ad: the link's
// own window, if it asked for one, still opens.
enum PopupAds {
    /// What the click script saw under the pointer (PopupGestureRelay).
    struct Click: Equatable {
        /// The link clicked, if the click was on one: its address and target.
        var link: URL?
        var target: String = ""
        /// Nothing a click is meant for: no link, button, field or anything
        /// drawn with the pointing hand.
        var inert = false
        /// An invisible layer over most of the page.
        var cover = false
        var time: TimeInterval = ProcessInfo.processInfo.systemUptime

        /// Still the click a window now can belong to.
        func fresh(now: TimeInterval = ProcessInfo.processInfo.systemUptime) -> Bool {
            now >= time && now - time <= 1.5
        }
    }

    /// Why a window was stopped, for the bench and the notice.
    enum Reason: String {
        case listed, besideLink, inert, cover, selfCopy, tabUnder
    }

    /// The last one stopped, for the bench.
    @MainActor static var last: Reason?

    /// How long after a click opened a tab the page sending itself to
    /// another site counts as a tab-under.
    static let tabUnderWindow: TimeInterval = 3

    // MARK: - the window

    /// Whether a window the page asked for on a click is an ad, and why.
    /// `script`: the page's window.open, not a link's own new tab. `sized`:
    /// a window at the page's size (a sign-in, a share sheet), never judged
    /// but by the lists.
    static func reason(for url: URL?, page: URL?, click: Click?, script: Bool, sized: Bool,
                       listed: (URL?) -> Bool = PopupAds.listed) -> Reason? {
        let site = BlockedPopups.site(of: url), here = BlockedPopups.site(of: page)
        if listed(url), site != here { return .listed }
        guard script, !sized, let click, click.fresh() else { return nil }
        // A copy of the page you're on, in a new tab, from your click: the
        // first half of a tab-under (some sites' every click), the page about to
        // swap itself for an ad behind it. Neither half is wanted.
        if let url, let page, same(url, page), click.link.map({ !same($0, page) }) ?? true { return .selfCopy }
        // The page's own site, or nothing anybody could go to: not an ad.
        if let site, site == here { return nil }
        if click.cover { return .cover }
        if let link = click.link {
            // The link's own site is the link's: a script opening it is the
            // site doing the link its own way.
            let linked = BlockedPopups.site(of: link)
            if linked == nil || linked == site { return nil }
            return .besideLink
        }
        return click.inert ? .inert : nil
    }

    /// Whether a page sending itself to `url` by script is a tab-under: to a
    /// site that is neither the page's nor the link you clicked, in the
    /// moments after a click of yours opened a tab from it (or tried to),
    /// or straight from a click on nothing a click is meant for, whichever
    /// the site does first.
    static func tabUnder(to url: URL?, from page: URL?, opened: (time: TimeInterval, link: URL?)?,
                         click: Click? = nil, now: TimeInterval = ProcessInfo.processInfo.systemUptime) -> Bool {
        guard let site = BlockedPopups.site(of: url), site != BlockedPopups.site(of: page) else { return false }
        if let opened, now >= opened.time, now - opened.time <= tabUnderWindow {
            if let link = opened.link, BlockedPopups.site(of: link) == site { return false }
            return true
        }
        if let click, click.fresh(now: now), click.inert || click.cover { return true }
        return false
    }

    /// The same page: one address, the #part aside.
    static func same(_ one: URL, _ other: URL) -> Bool {
        func bare(_ url: URL) -> String {
            var parts = URLComponents(url: url, resolvingAgainstBaseURL: false)
            parts?.fragment = nil
            return (parts?.string ?? url.absoluteString).lowercased().trimmingCharacters(in: CharacterSet(charactersIn: "/"))
        }
        return bare(one) == bare(other)
    }

    // MARK: - the window an ad gets instead

    /// A stopped ad's window, as far as the page can tell: a real one, so
    /// window.open doesn't answer null. Players on the sites that do this
    /// carry on from the ad straight into `w.blur()` or `w.location = …`
    /// without a check, and null threw there, ending the click's handler
    /// before the video started, or was taken for a pop-up blocker and the
    /// player refused to play ("Video Error, Code 4"). uBlock Origin lets the
    /// window open and closes it; this one never opens: no view on screen,
    /// every load in it refused (the ad's address is never asked for), and
    /// gone after a few seconds, as a closed pop-up would be.
    @MainActor static func decoy(_ configuration: WKWebViewConfiguration) -> WKWebView {
        configuration.userContentController = WKUserContentController()
        let view = WKWebView(frame: CGRect(x: 0, y: 0, width: 1, height: 1), configuration: configuration)
        view.navigationDelegate = Decoy.shared
        view.uiDelegate = Decoy.shared
        decoys.append(view)
        DispatchQueue.main.asyncAfter(deadline: .now() + 8) {
            view.stopLoading()
            decoys.removeAll { $0 === view }
        }
        return view
    }

    @MainActor private static var decoys: [WKWebView] = []
    /// How many are held now, for the bench.
    @MainActor static var decoysHeld: Int { decoys.count }

    private final class Decoy: NSObject, WKNavigationDelegate, WKUIDelegate {
        @MainActor static let shared = Decoy()

        func webView(_ webView: WKWebView, decidePolicyFor navigationAction: WKNavigationAction,
                     decisionHandler: @escaping @MainActor (WKNavigationActionPolicy) -> Void) {
            decisionHandler(.cancel)
        }

        func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration,
                     for navigationAction: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
            nil
        }
    }

    // MARK: - the lists' pop-up ad servers

    /// Hosts the filter lists you use name in `||host^$popup` rules.
    @MainActor private(set) static var hosts: Set<String> = []
    /// For a test run: hosts to take as listed.
    @MainActor static var benchHosts: Set<String> = []

    @MainActor static func listed(_ url: URL?) -> Bool {
        guard var host = url?.host()?.lowercased(), !host.isEmpty else { return false }
        let all = hosts.union(benchHosts)
        guard !all.isEmpty else { return false }
        // The host or any domain above it: ||ads.example^ covers x.ads.example.
        while true {
            if all.contains(host) { return true }
            guard let dot = host.firstIndex(of: ".") else { return false }
            host = String(host[host.index(after: dot)...])
            if !host.contains(".") { return false }
        }
    }

    @MainActor private static var reading: Task<Void, Never>?

    /// Read again from the lists turned on, off the main thread; a moment
    /// after the last change, as lists come in in a run.
    @MainActor static func reload(_ sources: [FilterLists.Source]) {
        let files = sources.filter(\.on).map { FilterLists.copy(of: $0.id) }
        reading?.cancel()
        reading = Task.detached(priority: .utility) {
            try? await Task.sleep(for: .seconds(2))
            guard !Task.isCancelled else { return }
            var found: Set<String> = []
            for file in files {
                guard let text = try? String(contentsOf: file, encoding: .utf8) else { continue }
                found.formUnion(popupHosts(in: text))
            }
            let read = found
            await MainActor.run { if !Task.isCancelled { hosts = read } }
        }
    }

    /// The hosts in a list's `||host^$popup` rules: only whole hosts, only
    /// for every site (a rule kept to some sites with domain= is left out),
    /// never an exception (@@).
    nonisolated static func popupHosts(in text: String) -> Set<String> {
        var out: Set<String> = []
        text.enumerateLines { line, _ in
            guard line.hasPrefix("||"), let dollar = line.lastIndex(of: "$") else { return }
            let options = line[line.index(after: dollar)...].split(separator: ",")
            guard options.contains(where: { $0 == "popup" || $0 == "popunder" }),
                  !options.contains(where: { $0.hasPrefix("domain=") || $0.hasPrefix("~") || $0 == "badfilter" }) else { return }
            var pattern = line[line.index(line.startIndex, offsetBy: 2)..<dollar]
            if pattern.hasSuffix("^") { pattern = pattern.dropLast() } else { return }
            let host = pattern.lowercased()
            guard host.contains("."), host.allSatisfy({ $0.isLetter || $0.isNumber || $0 == "." || $0 == "-" }) else { return }
            out.insert(host)
        }
        return out
    }
}

extension Browser {
    /// A picture given as a data: address: data:image/…, never an SVG.
    nonisolated static func dataPicture(_ url: URL?) -> Bool {
        guard let url, url.scheme?.lowercased() == "data" else { return false }
        let head = url.absoluteString.prefix(40).lowercased()
        return head.hasPrefix("data:image/") && !head.hasPrefix("data:image/svg")
    }
}
