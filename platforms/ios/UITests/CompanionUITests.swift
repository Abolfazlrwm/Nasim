import XCTest

final class CompanionUITests: XCTestCase {
    func testBundledDashboardRunsInsideWebKit() {
        continueAfterFailure = false
        let app = XCUIApplication()
        app.launch()
        let web = app.webViews.firstMatch
        XCTAssertTrue(web.waitForExistence(timeout: 20))
        let content = web.descendants(matching: .any)
        let city = content.matching(NSPredicate(format: "label == %@", "تهران · تهران")).firstMatch
        XCTAssertTrue(city.waitForExistence(timeout: 20))

        // WebKit can expose aria-pressed as a toggle rather than an AXButton.
        // Match the accessible action, not the glyph or the native control class.
        func action(_ text: String) -> XCUIElement {
            content.matching(NSPredicate(format: "label ENDSWITH %@", text)).firstMatch
        }
        let add = action("نشان کردن شهر")
        let remove = action("حذف نشان شهر")
        if remove.exists { remove.tap() }
        XCTAssertTrue(add.waitForExistence(timeout: 10))
        add.tap()
        XCTAssertTrue(remove.waitForExistence(timeout: 10))
        let favorite = web.buttons["تهران"]
        XCTAssertTrue(favorite.waitForExistence(timeout: 10))
        remove.tap()
        XCTAssertTrue(add.waitForExistence(timeout: 10))
        XCTAssertFalse(favorite.exists)
    }
}
