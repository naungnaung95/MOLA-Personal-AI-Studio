"""Run only against a disposable local HTTPS stack using fictional accounts."""
import secrets
from io import BytesIO

from PIL import Image

from playwright.sync_api import expect, sync_playwright


def check_eye(page, value):
    field = page.locator('input[name="password"]')
    expect(field).to_have_attribute("type", "password")
    field.fill(value)
    page.get_by_role("button", name="Show password", exact=True).click()
    expect(field).to_have_attribute("type", "text")
    expect(field).to_have_value(value)
    page.get_by_role("button", name="Hide password", exact=True).press("Space")
    expect(field).to_have_attribute("type", "password")
    expect(field).to_have_value(value)


def smoke():
    identity = secrets.token_hex(8) + "@example.org"
    password = secrets.token_urlsafe(24)
    with sync_playwright() as driver:
        browser = driver.chromium.launch()
        try:
            page = browser.new_page()
            page.goto("https://localhost")
            submissions = []
            page.on("request", lambda req: submissions.append(req.method) if req.method == "POST" else None)
            page.get_by_role("button", name="Forgot password?", exact=True).click()
            check_eye(page, password)
            expect(page.locator('input[name="code"]')).to_have_attribute("type", "password")
            page.get_by_role("button", name="Back to login", exact=True).click()
            page.get_by_role("button", name="Register", exact=True).click()
            page.get_by_label("Email").fill(identity)
            check_eye(page, password)
            assert not submissions
            page.get_by_role("button", name="Create account").click()
            page.get_by_role("button", name="Saved · Sign in").click()
            page.get_by_label("Email").fill(identity)
            check_eye(page, password + "-wrong")
            page.get_by_role("button", name="Show password", exact=True).click()
            page.get_by_role("button", name="Sign in", exact=True).click()
            expect(page.get_by_role("status")).to_contain_text("login/401")
            expect(page.locator('input[name="password"]')).to_have_attribute("type", "password")
            page.get_by_label("Password ·").fill(password)
            page.get_by_role("button", name="Sign in", exact=True).click()
            page.get_by_label("Project name").fill("Test storyboard")
            page.get_by_role("button", name="Create project").click()
            project = page.get_by_role("combobox", name="Project", exact=True)
            expect(project).to_contain_text("Test storyboard")
            page.get_by_role("button", name="Library", exact=True).click()
            image = BytesIO()
            Image.new("RGB", (32, 24), "blue").save(image, format="PNG")
            page.locator('input[type="file"]').set_input_files({
                "name": "preview.png", "mimeType": "image/png", "buffer": image.getvalue()
            })
            page.get_by_role("button", name="Upload media", exact=True).click()
            thumbnail = page.locator(".library-image-card img")
            expect(thumbnail).to_be_visible()
            expect(thumbnail).to_have_js_property("naturalWidth", 32)
            output_panel = page.locator(".output-panel")
            import_panel = page.locator(".import-panel")
            expect(output_panel).to_be_visible()
            expect(import_panel).to_be_visible()
            expect(page.get_by_role("heading", name="Media Studio")).to_be_visible()
            expect(output_panel.get_by_role("heading", name="Video Exports")).to_be_visible()
            expect(import_panel.get_by_role("heading", name="Media Library")).to_be_visible()
            file_input = import_panel.locator('input[type="file"]')
            expect(file_input).to_be_visible()
            expect(output_panel.locator(".library-video-card")).to_have_count(0)
            expect(output_panel.locator(".empty-state")).to_contain_text("No finished videos yet")
            expect(import_panel.locator(".library-image-card")).to_have_count(1)
            for width in (1280, 375):
                page.set_viewport_size({"width": width, "height": 900})
                output_box = output_panel.bounding_box()
                import_box = import_panel.bounding_box()
                zone_box = import_panel.locator(".upload-dropzone").bounding_box()
                file_box = file_input.bounding_box()
                assert file_box["width"] > 180
                assert file_box["x"] >= zone_box["x"]
                assert file_box["x"] + file_box["width"] <= zone_box["x"] + zone_box["width"] + 1
                if width > 900:
                    assert output_box["x"] + output_box["width"] <= import_box["x"] + 1
                else:
                    assert output_box["y"] + output_box["height"] <= import_box["y"] + 1
            page.set_viewport_size({"width": 1280, "height": 800})
            page.get_by_role("button", name="Studio", exact=True).click()
            ratio = page.locator('select[name="frame_ratio"]')
            expect(ratio).to_have_value("16:9")
            bar = page.get_by_role("progressbar", name="Video export progress")
            notice = page.locator(".export-notice")
            for width in (1280, 375):
                page.set_viewport_size({"width": width, "height": 800})
                expect(bar).to_be_visible()
                expect(bar).to_have_js_property("value", 0)
                expect(notice).to_have_css("color", "rgb(189, 32, 43)")
                export = page.locator(".export-button").bounding_box()
                line = bar.bounding_box()
                assert export["y"] + export["height"] <= line["y"]
                assert line["y"] + line["height"] <= notice.bounding_box()["y"]
            page.set_viewport_size({"width": 1280, "height": 800})
            ratio.select_option("9:16")
            expect(ratio).to_have_value("9:16")
            choice = page.locator(".image-choice")
            expect(choice).to_be_visible()
            expect(choice.locator("img")).to_have_js_property("naturalWidth", 32)
            choice.click()
            scene_preview = page.locator(".scene-row img")
            expect(scene_preview).to_be_visible()
            expect(scene_preview).to_have_js_property("naturalWidth", 32)
            page.get_by_role("button", name="Library", exact=True).click()
            page.once("dialog", lambda dialog: dialog.accept())
            page.get_by_role("button", name="Delete photo", exact=True).click()
            expect(page.locator(".library-image-card")).to_have_count(0)
            page.get_by_role("button", name="Studio", exact=True).click()
            expect(page.locator(".scene-row")).to_have_count(0)
            page.reload()
            project = page.get_by_role("combobox", name="Project", exact=True)
            expect(project).to_contain_text("Test storyboard")
            expect(page.get_by_role("button", name="Admin", exact=True)).to_have_count(0)
            page.get_by_role("button", name="Wallet", exact=True).click()
            contact = page.get_by_role("link", name="Contact @MOLA_Suppor_t on Telegram")
            expect(contact).to_have_attribute("href", "https://t.me/MOLA_Suppor_t")
            expect(page.locator("input[type=file]")).to_have_count(0)
            page.get_by_role("button", name="Settings", exact=True).click()
            check_eye(page, password)
            page.get_by_role("button", name="Sign out").click()
            expect(page.get_by_role("button", name="Sign in", exact=True)).to_be_visible()
        finally:
            browser.close()


if __name__ == "__main__":
    smoke()
