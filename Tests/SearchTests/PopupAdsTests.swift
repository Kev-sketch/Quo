import XCTest
@testable import Search

/// Pop-up ads riding on a click (PopupAds): the lists' pop-up servers, and
/// which windows are taken for ads.
final class PopupAdsTests: XCTestCase {
    func testReadsTheListsPopupServers() {
        let list = """
        ! a comment
        ||popads.example^$popup
        ||ads.example.net^$popup,third-party
        ||onclick.example^$popunder
        ||kept.example^$popup,domain=one.example
        @@||allowed.example^$popup
        ||path.example/ads^$popup
        ||script.example^$script
        example.com##.ad
        """
        XCTAssertEqual(PopupAds.popupHosts(in: list), ["popads.example", "ads.example.net", "onclick.example"])
    }

    private let page = URL(string: "https://listing.example/list")!
    private func click(link: String? = nil, target: String = "", inert: Bool = false, cover: Bool = false) -> PopupAds.Click {
        PopupAds.Click(link: link.flatMap(URL.init(string:)), target: target, inert: inert, cover: cover)
    }
    private func reason(_ url: String, _ click: PopupAds.Click?, script: Bool = true, sized: Bool = false,
                        listed: Set<String> = []) -> PopupAds.Reason? {
        PopupAds.reason(for: URL(string: url), page: page, click: click, script: script, sized: sized,
                        listed: { url in url?.host().map { listed.contains($0) } ?? false })
    }

    func testAdsRidingOnAClick() {
        XCTAssertEqual(reason("https://ad.example/x", click(link: "https://files.example/get")), .besideLink)
        XCTAssertEqual(reason("https://ad.example/x", click(inert: true)), .inert)
        XCTAssertEqual(reason("https://ad.example/x", click(cover: true)), .cover)
        XCTAssertEqual(reason("https://pop.example/", click(), listed: ["pop.example"]), .listed)
        // A list's server even without a click to judge.
        XCTAssertEqual(reason("https://pop.example/", nil, listed: ["pop.example"]), .listed)
    }

    func testWindowsThatStillOpen() {
        // No left-click to judge it by (the right-click menu's Open Image in
        // New Window, a key): only the lists' servers are stopped.
        XCTAssertNil(reason("https://cdn.example/photo.jpg", nil))
        // The link's own new tab, never judged.
        XCTAssertNil(reason("https://ad.example/x", click(link: "https://files.example/get"), script: false))
        // A script opening the link's own site.
        XCTAssertNil(reason("https://files.example/get?id=2", click(link: "https://files.example/get")))
        // The page's own site.
        XCTAssertNil(reason("https://listing.example/details", click(inert: true)))
        // A button, or anything drawn with the pointing hand.
        XCTAssertNil(reason("https://share.example/", click()))
        // A window at the page's size: a sign-in, a share sheet.
        XCTAssertNil(reason("https://accounts.example/", click(inert: true), sized: true))
        // A click long gone.
        var old = click(inert: true)
        old.time -= 5
        XCTAssertNil(reason("https://ad.example/x", old))
    }

    func testTabUnder() {
        let now = ProcessInfo.processInfo.systemUptime
        let link = URL(string: "https://files.example/get")!
        XCTAssertTrue(PopupAds.tabUnder(to: URL(string: "https://ad.example/"), from: page, opened: (now - 0.5, link), now: now))
        XCTAssertFalse(PopupAds.tabUnder(to: URL(string: "https://ad.example/"), from: page, opened: (now - 10, link), now: now))
        XCTAssertFalse(PopupAds.tabUnder(to: URL(string: "https://listing.example/next"), from: page, opened: (now - 0.5, link), now: now))
        XCTAssertFalse(PopupAds.tabUnder(to: URL(string: "https://files.example/thanks"), from: page, opened: (now - 0.5, link), now: now))
        XCTAssertFalse(PopupAds.tabUnder(to: URL(string: "https://ad.example/"), from: page, opened: nil, now: now))
        // Straight from a click on nothing clickable, before any tab opens.
        var inert = click(inert: true)
        inert.time = now - 0.2
        XCTAssertTrue(PopupAds.tabUnder(to: URL(string: "https://ad.example/"), from: page, opened: nil, click: inert, now: now))
        var button = click()
        button.time = now - 0.2
        XCTAssertFalse(PopupAds.tabUnder(to: URL(string: "https://ad.example/"), from: page, opened: nil, click: button, now: now))
    }

    /// A site-wide click: a copy of the page you're on, opened in a new tab.
    func testACopyOfThePageIsTheTabUndersFirstHalf() {
        XCTAssertEqual(reason(page.absoluteString, click(inert: true)), .selfCopy)
        XCTAssertEqual(reason(page.absoluteString + "#top", click()), .selfCopy)
        // A link to another page of the site, opened by script: the link's.
        XCTAssertNil(reason("https://listing.example/details", click(link: "https://listing.example/details")))
        // A sized window of the page itself (a print view): left alone.
        XCTAssertNil(reason(page.absoluteString, click(), sized: true))
    }
}
