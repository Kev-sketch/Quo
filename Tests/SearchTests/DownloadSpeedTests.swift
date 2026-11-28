import XCTest
@testable import Search

/// The speed a download shows (FetchEntry.measure): over the last few
/// seconds, nothing for the first two, at most a change a second.
@MainActor
final class DownloadSpeedTests: XCTestCase {
    private func entry() -> FetchEntry {
        FetchEntry(name: "film.mkv", request: nil, webView: nil)
    }

    func testNothingUntilTwoSecondsIn() {
        let e = entry()
        let start = Date()
        e.measure(0, at: start)
        e.measure(10_000_000, at: start.addingTimeInterval(1))
        XCTAssertNil(e.bytesPerSecond)
        e.measure(20_000_000, at: start.addingTimeInterval(2))
        XCTAssertEqual(e.bytesPerSecond ?? 0, 10_000_000, accuracy: 1)
    }

    func testFollowsTheLastFewSeconds() {
        let e = entry()
        let start = Date()
        // Fast for ten seconds, then slow: the figure is the slow one once
        // the fast seconds have left the window.
        var bytes: Int64 = 0
        for s in 0...10 {
            e.measure(bytes, at: start.addingTimeInterval(Double(s)))
            bytes += 50_000_000
        }
        for s in 11...20 {
            bytes += 1_000_000
            e.measure(bytes, at: start.addingTimeInterval(Double(s)))
        }
        XCTAssertEqual(e.bytesPerSecond ?? 0, 1_000_000, accuracy: 1)
    }

    func testAtMostOnceASecond() {
        let e = entry()
        let start = Date()
        e.measure(0, at: start)
        e.measure(20_000_000, at: start.addingTimeInterval(2))
        let first = e.bytesPerSecond
        e.measure(80_000_000, at: start.addingTimeInterval(2.5))
        XCTAssertEqual(e.bytesPerSecond, first)
    }

    func testStartingAgainForgetsTheOldCount() {
        let e = entry()
        let start = Date()
        e.measure(500_000_000, at: start)
        e.measure(0, at: start.addingTimeInterval(1))
        e.measure(4_000_000, at: start.addingTimeInterval(3))
        XCTAssertEqual(e.bytesPerSecond ?? 0, 2_000_000, accuracy: 1)
    }

    func testSpeedReadsLikeTheMacsSizes() {
        let text = FetchEntry.speed(12_400_000)
        XCTAssertTrue(text.hasSuffix("MB/s"), text)
    }
}
