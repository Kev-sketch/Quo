import AppKit
import SwiftUI
import XCTest
@testable import Search

/// Verifies that dragging, reordering and split-targeting keep working when
/// the sidebar (>40 loose tabs) and top strip (overflowing) switch to lazy
/// stacks.
@MainActor
final class LongListDragTests: XCTestCase {
    private var browsers: [Browser] = []
    private var windows: [NSWindow] = []
    private var restorePreferences: (() -> Void)?
    private var activationPolicy: NSApplication.ActivationPolicy?

    override class func setUp() {
        setenv("SEARCH_PROBE", "long-list-drag-\(getpid())", 1)
        super.setUp()
    }

    override class func tearDown() {
        if let world = Store.world, world.hasPrefix("long-list-drag-") {
            try? FileManager.default.removeItem(at: Store.folder)
            UserDefaults.standard.removePersistentDomain(forName: "com.officecommun.search.test.\(world)")
        }
        super.tearDown()
    }

    override func tearDown() async throws {
        TabDrag.testPointer = nil
        for window in windows { window.contentView = nil; window.close() }
        for browser in browsers {
            browser.window = nil
            browser.cancelTabEdit()
            for tab in browser.tabs where tab.pin != nil { browser.unpin(tab) }
            browser.closeAll()
        }
        restorePreferences?()
        if let activationPolicy { NSApp.setActivationPolicy(activationPolicy) }
        windows.removeAll()
        browsers.removeAll()
        try await settle()
        try await super.tearDown()
    }

    func testSidebarReordersWith55TabsInLazyVStack() async throws {
        let browser = makeBrowser(count: 55, sidebar: true)
        let first = browser.tabs[0]
        let second = browser.tabs[1]
        let third = browser.tabs[2]
        browser.select(browser.tabs[5])
        let window = makeWindow(root: SideBar(browser: browser, prefs: browser.prefs),
                                width: browser.prefs.sideWidth, height: 500)
        try await settle()

        let start = NSPoint(x: 70, y: window.frame.height - Metrics.strip - 14)
        try await send(.leftMouseDown, at: start, in: window)
        XCTAssertEqual(browser.activeID, first.id, "press selects row 0 in 55-tab sidebar")
        for distance in stride(from: CGFloat(6), through: 66, by: 6) {
            try await send(.leftMouseDragged, at: NSPoint(x: start.x, y: start.y - distance), in: window)
        }
        try await send(.leftMouseUp, at: NSPoint(x: start.x, y: start.y - 66), in: window)
        try await settle()

        let landed = browser.tabs.firstIndex { $0.id == first.id }
        XCTAssertEqual(landed, 2, "dragged row landed cleanly at slot 2 (got \(String(describing: landed)))")
        XCTAssertEqual(browser.tabs[0].id, second.id, "row 1 shifted up to slot 0")
        XCTAssertEqual(browser.tabs[1].id, third.id, "row 2 shifted up to slot 1")
        XCTAssertNil(browser.editingTab)
    }

    func testSidebarAutoScrollsPastFoldWhileDraggingNearBottomEdge() async throws {
        let browser = makeBrowser(count: 60, sidebar: true)
        let dragged = browser.tabs[1]
        browser.select(browser.tabs[5])
        let window = makeWindow(root: SideBar(browser: browser, prefs: browser.prefs),
                                width: browser.prefs.sideWidth, height: 500)
        try await settle()

        let start = NSPoint(x: 70, y: window.frame.height - Metrics.strip - 14 - 30)
        // Hold near the bottom edge of the scroll view (foot is ~46pt tall).
        let bottomEdge = NSPoint(x: 70, y: 62)
        try await send(.leftMouseDown, at: start, in: window)
        for step in 1...8 {
            let y = start.y + (bottomEdge.y - start.y) * CGFloat(step) / 8.0
            try await send(.leftMouseDragged, at: NSPoint(x: 70, y: y), in: window)
        }
        // Hold steady near the bottom edge so auto-scroll advances below the fold.
        try await Task.sleep(for: .milliseconds(500))
        let beforeNudge = try XCTUnwrap(browser.tabs.firstIndex { $0.id == dragged.id })
        // Small nudge to confirm DragGesture.onChanged doesn't jump or double-count scroll delta.
        try await send(.leftMouseDragged, at: NSPoint(x: 70, y: bottomEdge.y - 2), in: window)
        let afterNudge = try XCTUnwrap(browser.tabs.firstIndex { $0.id == dragged.id })
        try await send(.leftMouseUp, at: NSPoint(x: 70, y: bottomEdge.y - 2), in: window)
        try await settle()

        let finalIndex = try XCTUnwrap(browser.tabs.firstIndex { $0.id == dragged.id })
        XCTAssertGreaterThan(beforeNudge, 16, "auto-scroll carried row past the initial fold (beforeNudge=\(beforeNudge), afterNudge=\(afterNudge))")
        XCTAssertLessThanOrEqual(abs(afterNudge - beforeNudge), 2, "nudging mouse after auto-scroll must not jump (before=\(beforeNudge), after=\(afterNudge))")
        XCTAssertEqual(finalIndex, afterNudge, "releasing keeps the row where auto-scroll placed it")
        XCTAssertEqual(browser.tabs.count, 60)
    }

    func testSidebarRowSplitDragWith55Tabs() async throws {
        let browser = makeBrowser(count: 55, sidebar: true, splitView: true)
        let t = browser.tabs
        browser.select(t[0])
        let side = browser.prefs.sideWidth
        let window = makeWindow(root: HStack(spacing: 0) {
            SideBar(browser: browser, prefs: browser.prefs).frame(width: side)
            Rectangle().fill(Color.white)
                .background { SplitDropZone(browser: browser, tab: browser.active, kind: .stage) }
                .frame(width: 600)
        }, width: side + 600, height: 400)
        browser.window = window
        try await settle()

        let start = NSPoint(x: 70, y: window.frame.height - Metrics.strip - 14 - 2 * 30)
        let end = NSPoint(x: side + 600 * 0.95, y: window.frame.height - Metrics.strip - 70)
        try await send(.leftMouseDown, at: start, in: window)
        var x = start.x
        while x < end.x {
            x = min(end.x, x + 12)
            try await send(.leftMouseDragged, at: NSPoint(x: x, y: start.y), in: window)
        }
        XCTAssertEqual(browser.activeID, t[0].id, "previous page restored while hovering stage")
        try await Task.sleep(for: .milliseconds(300))
        try await send(.leftMouseUp, at: end, in: window)
        try await settle()

        let pair = try XCTUnwrap(browser.split(for: t[2]), "55-tab sidebar row splits with page")
        XCTAssertEqual(pair.tabs, [t[0].id, t[2].id])
    }

    func testTopStripReordersWith45OverflowingTabs() async throws {
        let browser = makeBrowser(count: 45, sidebar: false)
        let first = browser.tabs[0]
        browser.select(first)
        let window = makeWindow(root: TabBar(browser: browser), width: 900, height: Metrics.strip)
        try await settle()

        let start = NSPoint(x: 130, y: Metrics.strip / 2)
        try await send(.leftMouseDown, at: start, in: window)
        for distance in stride(from: CGFloat(10), through: 240, by: 20) {
            try await send(.leftMouseDragged, at: NSPoint(x: start.x + distance, y: start.y), in: window)
        }
        try await send(.leftMouseUp, at: NSPoint(x: start.x + 240, y: start.y), in: window)
        try await settle()

        let landed = browser.tabs.firstIndex { $0.id == first.id }
        XCTAssertNotEqual(landed, 0, "overflowing top strip pill reordered cleanly (landed at \(String(describing: landed)), order=\(browser.tabs.prefix(5).map(\.title)))")
        XCTAssertEqual(browser.tabs.count, 45)
    }

    // MARK: - helpers

    private func makeBrowser(count: Int, sidebar: Bool, splitView: Bool = false) -> Browser {
        _ = NSApplication.shared
        activationPolicy = NSApp.activationPolicy()
        NSApp.setActivationPolicy(.prohibited)
        let prefs = Shared.prefs
        let previous = (prefs.sidebar, prefs.usesTabGroups, prefs.splitView, prefs.listsPins, prefs.roomyTabs)
        restorePreferences = {
            (prefs.sidebar, prefs.usesTabGroups, prefs.splitView, prefs.listsPins, prefs.roomyTabs) = previous
        }
        let browser = Browser(record: WindowRecord())
        browsers.append(browser)
        browser.prefs.sidebar = sidebar
        browser.prefs.usesTabGroups = false
        browser.prefs.splitView = splitView
        browser.prefs.listsPins = false
        browser.prefs.roomyTabs = false
        for i in 0..<count {
            if browser.tabs.last?.isBlank == false { browser.newTab() }
            browser.tabs.last?.restore(url: URL(string: "about:blank#tab-\(i)")!, title: "Tab \(i)")
        }
        return browser
    }

    private func makeWindow<V: View>(root: V, width: CGFloat, height: CGFloat) -> NSWindow {
        let window = NSWindow(contentRect: NSRect(x: -20_000, y: -20_000, width: width, height: height),
                              styleMask: .borderless, backing: .buffered, defer: false)
        window.isReleasedWhenClosed = false
        window.contentView = NSHostingView(rootView: root)
        window.orderFrontRegardless()
        windows.append(window)
        return window
    }

    private func settle() async throws {
        try await Task.sleep(for: .milliseconds(250))
    }

    private func send(_ type: NSEvent.EventType, at point: NSPoint, in window: NSWindow) async throws {
        TabDrag.testPointer = window.convertToScreen(NSRect(origin: point, size: .zero)).origin
        let event = try XCTUnwrap(NSEvent.mouseEvent(
            with: type, location: point, modifierFlags: [], timestamp: ProcessInfo.processInfo.systemUptime,
            windowNumber: window.windowNumber, context: nil, eventNumber: 0, clickCount: 1,
            pressure: type == .leftMouseUp ? 0 : 1
        ))
        window.sendEvent(event)
        try await Task.sleep(for: .milliseconds(30))
    }
}
