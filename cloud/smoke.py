"""Run only against a disposable local HTTPS stack using fictional accounts."""
import secrets

from playwright.sync_api import expect, sync_playwright


def smoke():
    identity = secrets.token_hex(8) + "@example.org"
    password = secrets.token_urlsafe(24)
    with sync_playwright() as driver:
        browser = driver.chromium.launch()
        try:
            page = browser.new_page()
            page.goto("https://localhost")
            page.get_by_role("button", name="Register", exact=True).click()
            page.get_by_label("Email").fill(identity)
            page.get_by_label("Password ·").fill(password)
            page.get_by_role("button", name="Create account").click()
            page.get_by_role("button", name="Saved · Sign in").click()
            page.get_by_label("Email").fill(identity)
            page.get_by_label("Password ·").fill(password + "-wrong")
            page.get_by_role("button", name="Sign in", exact=True).click()
            expect(page.get_by_role("status")).to_contain_text("login/401")
            page.get_by_label("Password ·").fill(password)
            page.get_by_role("button", name="Sign in", exact=True).click()
            page.get_by_label("Project name").fill("Test storyboard")
            page.get_by_role("button", name="Create project").click()
            project = page.get_by_role("combobox", name="Project", exact=True)
            expect(project).to_contain_text("Test storyboard")
            page.reload()
            expect(project).to_contain_text("Test storyboard")
            expect(page.get_by_role("button", name="Admin", exact=True)).to_have_count(0)
            page.get_by_role("button", name="Wallet", exact=True).click()
            contact = page.get_by_role("link", name="Contact @MOLA_Suppor_t on Telegram")
            expect(contact).to_have_attribute("href", "https://t.me/MOLA_Suppor_t")
            expect(page.locator("input[type=file]")).to_have_count(0)
            page.get_by_role("button", name="Sign out").click()
            expect(page.get_by_role("button", name="Sign in", exact=True)).to_be_visible()
        finally:
            browser.close()


if __name__ == "__main__":
    smoke()
