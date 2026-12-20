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


def check_video_ui(browser):
    # Isolated fake routes for the admin UI. No account changes or provider calls.
    page = browser.new_page()
    submitted = []
    studio = {"projects": [{"id": "demo", "name": "Sunrise"}], "jobs": [], "assets": []}
    me = {"email": "demo@example.org", "role": "admin", "balance": 0, "reserved": 0,
          "admin_free": True, "kie_enabled": False, "wavespeed_enabled": False}

    def fake(route):
        import json
        path = route.request.url.split("/api/")[-1]
        if path == "admin/wan":
            body = route.request.post_data_json
            submitted.append(body)
            studio["jobs"] = [{"id": "job", "created": 1, "status": "kie_waiting",
                               "payload": json.dumps(dict(body, credits=0)), "progress": 30}]
            return route.fulfill(json={"id": "job"})
        route.fulfill(json={"me": me, "studio": studio}.get(path, {}))

    page.route("**/api/**", fake)
    page.goto("https://localhost")
    expect(page.get_by_text("Provider disabled", exact=True)).to_be_disabled()
    expect(page.get_by_text("bash video-studio.sh live kie", exact=True)).to_be_visible()
    me.update(kie_enabled=True, wavespeed_enabled=True)
    studio["assets"] = [{"id":"sample","kind":"image"}]
    page.reload()
    expect(page.get_by_text("New generation", exact=True)).to_be_visible()
    for width in (390, 768, 1440):
        page.set_viewport_size({"width": width, "height": 900})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    prompt = page.locator("#wan-prompt")
    prompt.fill("က" * 2999 + "🎬")
    expect(page.locator("#prompt-count")).to_have_text("3000 / 3000")
    expect(page.get_by_text("+ Slow push", exact=True)).to_be_disabled()
    page.get_by_label("Library image", exact=True).select_option("sample")
    page.get_by_text("Remove photo", exact=True).click()
    expect(page.get_by_label("Library image", exact=True)).to_have_value("")
    expect(prompt).to_have_value("က" * 2999 + "🎬")
    page.get_by_label("Library image", exact=True).select_option("sample")
    prompt.fill("x" * 3001)
    expect(page.get_by_text("Shorten your prompt", exact=True)).to_be_disabled()
    page.get_by_text("Clear prompt", exact=True).click()
    expect(prompt).to_have_value("")
    expect(page.get_by_label("Library image", exact=True)).to_have_value("sample")
    page.get_by_text("Wan 2.2 5B", exact=True).click()
    expect(page.get_by_text("Text to video", exact=True)).to_be_disabled()
    expect(page.get_by_text("US$0.05 · 0 MOLA", exact=True)).to_be_visible()
    page.get_by_text("Wan 2.6", exact=True).click()
    page.get_by_text("Text to video", exact=True).click()
    page.get_by_text("+ Slow push", exact=True).click()
    review = page.get_by_text("Review generation →", exact=True)
    review.click()
    page.get_by_text("Cancel", exact=True).click()
    assert not submitted
    review.click()
    page.get_by_text("Generate video", exact=True).click()
    expect(page.locator(".job-display")).to_contain_text("Processing")
    assert len(submitted) == 1 and submitted[0]["image"] is None and submitted[0]["audio"]
    page.close()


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
                assert abs(output_box["x"] - import_box["x"]) <= 1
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
            check_video_ui(browser)
        finally:
            browser.close()


if __name__ == "__main__":
    smoke()
