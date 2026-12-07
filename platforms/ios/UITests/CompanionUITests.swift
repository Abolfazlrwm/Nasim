import XCTest

final class CompanionUITests: XCTestCase {
    func testBundledDashboardRunsInsideWebKit() {
        let app = XCUIApplication()
        app.launch()
        let web = app.webViews.firstMatch
        XCTAssertTrue(web.waitForExistence(timeout: 20))
        // Only JS renders this title: a static HTML shell cannot pass the check.
        let city = web.descendants(matching: .any).matching(
            NSPredicate(format: "label == %@", "تهران · تهران")
        ).firstMatch
        XCTAssertTrue(city.waitForExistence(timeout: 20))
        let star = web.buttons["☆ نشان کردن شهر"]
        XCTAssertTrue(star.waitForExistence(timeout: 10))
        star.tap()
        XCTAssertTrue(web.buttons["★ حذف نشان شهر"].waitForExistence(timeout: 10))
    }
}
