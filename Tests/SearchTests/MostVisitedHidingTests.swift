import XCTest
@testable import Search

/// A site taken out of the new tab's Most visited stays out, and the next
/// one comes up in its place (SpaceHomeBelow, Preferences.homeHiddenSites).
@MainActor
final class MostVisitedHidingTests: XCTestCase {
    func testATakenOutSiteStaysOutAndTheNextComesUp() {
        let history = History(file: "most-visited-\(UUID().uuidString).json")
        defer { history.retire() }
        for (i, times) in [5, 4, 3].enumerated() {
            for _ in 0..<times { history.record(URL(string: "https://www.site\(i).example/page")!, title: "Site \(i)") }
        }
        XCTAssertEqual(history.mostVisited(limit: 2).map(\.host), ["site0.example", "site1.example"])
        // Hidden by host, without www., as the row names it.
        XCTAssertEqual(history.mostVisited(limit: 2, hiding: ["site0.example"]).map(\.host), ["site1.example", "site2.example"])
        XCTAssertEqual(history.mostVisited(limit: 8, hiding: ["site0.example", "site1.example", "site2.example"]), [])
    }
}
