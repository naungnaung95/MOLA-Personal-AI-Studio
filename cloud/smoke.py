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


def check_wallet_prices(page):
    packs = page.get_by_role("table", name="MOLA credit packages")
    expect(packs).to_be_visible()
    expect(packs.locator("tbody tr")).to_have_count(5)
    for index, credits in enumerate([50, 100, 250, 500, 1000]):
        row = packs.locator("tbody tr").nth(index)
        expect(row.locator("th")).to_have_text(f"{credits:,}")
        expect(row.locator("td")).to_have_text([f"{credits * 500:,} Ks", f"{credits // 10} USDT"])
    expect(page.get_by_text("Preview prices only. Do not send real money.")).to_be_visible()


def check_video_ui(browser):
    # Isolated fake routes for the admin UI. No account changes or provider calls.
    page = browser.new_page()
    submitted = []
    studio = {"projects": [{"id": "demo", "name": "Sunrise"}], "jobs": [], "assets": []}
    me = {"email": "demo@example.org", "role": "admin", "balance": 0, "reserved": 0,
          "admin_free": True, "kie_enabled": False, "wavespeed_enabled": False}

    panel = {"today": 20, "monthly": 105, "held": 5, "invoices": 1, "cards": [
        {"id": key, "configured": True, "online": True, "paused": False, "queued": 0, "version": None}
        for key in ("kie", "wave", "customers")
    ]}

    account = {"limit": 5}

    def fake(route):
        import json
        path = route.request.url.split("/api/")[-1]
        if path.startswith("admin/profiles?"):
            return route.fulfill(json={"rows": [{"id":"customer", "role":"customer",
                "email":"sample@example.org", "suspended":0}], "more":False})
        if path == "admin/customers/customer/limit":
            assert route.request.method == "POST"
            account.update(route.request.post_data_json)
            return route.fulfill(json=account)
        if path.startswith("admin/customers/customer?"):
            return route.fulfill(json={"email":"sample@example.org", "suspended":0,
                "balance":10, "reserved":2, "cents":40, "limit":account["limit"], "today":2,
                "jobs":[], "more":False})
        if path.startswith("admin/profiles"):
            return route.fulfill(json={"rows": [], "more": False})
        if path == "admin/billing":
            return route.fulfill(json={"checked": 12345, "count": 0, "rows": []})
        if path == "admin/providers":
            return route.fulfill(json=panel)
        if path == "admin/providers/check":
            panel["cards"][0].update(balance=40, clips=1, status="Connected", checked=1234)
            return route.fulfill(json={"requested": ["kie"]})
        if path == "admin/providers/switch/kie":
            panel["cards"][0].update(paused=route.request.post_data_json["paused"])
            return route.fulfill(json=panel)
        if path == "admin/wan":
            body = route.request.post_data_json
            submitted.append(body)
            studio["jobs"] = [{"id": "job", "created": 1, "status": "kie_waiting",
                               "payload": json.dumps(dict(body, credits=0)), "progress": 30}]
            return route.fulfill(json={"id": "job"})
        route.fulfill(json={"me": me, "studio": studio}.get(path, {}))

    page.route("**/api/**", fake)
    page.goto("https://localhost")
    expect(page.locator('html[data-mola-ui="studio-pro"]')).to_have_count(1)
    expect(page.get_by_role("region", name="Storyboard preview")).to_be_visible()
    page.get_by_role("button", name="AI Video", exact=True).click()
    expect(page.get_by_text("Provider disabled", exact=True)).to_be_disabled()
    me.update(kie_enabled=True, wavespeed_enabled=True)
    page.reload()
    page.get_by_role("button", name="AI Video", exact=True).click()
    expect(page.get_by_text("New generation", exact=True)).to_be_visible()
    for width in (390, 768, 1440):
        page.set_viewport_size({"width": width, "height": 900})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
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
    page.get_by_role("button", name="Wallet", exact=True).click()
    expect(page.get_by_role("heading", name="Admin credit waiver")).to_be_visible()
    expect(page.get_by_role("heading", name="Payment simulator")).to_be_visible()
    check_wallet_prices(page)
    page.get_by_role("button", name="Admin", exact=True).click()
    panel_ui = page.get_by_role("region", name="AI provider management")
    expect(panel_ui).to_contain_text("$1.05")
    billing = page.get_by_role("region", name="Billing review")
    expect(billing).to_contain_text("No discrepancies found")
    billing.get_by_role("button", name="Run checks").click()
    expect(billing).to_contain_text("No discrepancies found")
    panel_ui.get_by_role("button", name="Test APIs & refresh balances").click()
    expect(panel_ui).to_contain_text("Low balance")
    page.once("dialog", lambda dialog: dialog.accept())
    panel_ui.get_by_role("button", name="Pause KIE").click()
    expect(panel_ui.get_by_role("button", name="Resume KIE")).to_be_visible()
    page.set_viewport_size({"width": 375, "height": 800})
    page.get_by_role("button", name="View profile", exact=False).first.click()
    customer = page.get_by_role("region", name="Customer management")
    expect(customer).to_contain_text("$0.40")
    expect(customer.get_by_label("Daily AI video limit")).to_have_value("5")
    customer.get_by_label("Daily AI video limit").fill("0")
    page.once("dialog", lambda dialog: dialog.accept())
    customer.get_by_role("button", name="Save limit").click()
    expect(customer).to_contain_text("2 / 0")
    assert account["limit"] == 0
    customer.get_by_text("Adjust credits").click()
    expect(customer.get_by_label("Transaction reference")).to_be_visible()
    assert customer.evaluate("el => el.scrollWidth <= el.clientWidth + 1")
    assert panel_ui.evaluate("el => el.scrollWidth <= el.clientWidth + 1")
    assert len(submitted) == 1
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
            expect(page.get_by_role("button", name="Add first photo")).to_be_visible()
            expect(page.get_by_role("heading", name="Export settings")).to_be_visible()
            page.get_by_role("button", name="Dashboard", exact=True).click()
            expect(page.locator(".sky-hero")).to_be_visible()
            assert page.evaluate("async () => (await fetch('/mola-sky.svg')).ok")
            identity_code = page.locator(".mola-identity code")
            expect(identity_code).to_have_css("color", "rgb(191, 23, 50)")
            mola_id = identity_code.inner_text()
            page.context.grant_permissions(["clipboard-read", "clipboard-write"])
            page.get_by_role("button", name="Copy MOLA ID").click()
            expect(page.locator(".mola-identity")).to_contain_text("Copied")
            assert page.evaluate("navigator.clipboard.readText()") == mola_id
            for width in (320, 390, 768, 1440):
                page.set_viewport_size({"width":width,"height":900})
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.get_by_role("button", name="Open Studio", exact=True).click()
            for width in (375, 768, 1280):
                page.set_viewport_size({"width": width, "height": 900})
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                preview = page.locator(".film-studio .monitor").bounding_box()
                settings = page.locator(".film-studio .output-settings").bounding_box()
                if width == 1280:
                    controls = [page.locator(".project-bar "+field).bounding_box()
                                for field in ("select", "input", "button.primary-button")]
                    assert abs(controls[0]["width"] - controls[1]["width"]) <= 1
                    assert all(abs(c["y"] - controls[0]["y"]) <= 1 and
                               c["height"] == controls[0]["height"] for c in controls)
                    assert settings["x"] >= preview["x"] + preview["width"]
                else:
                    assert settings["y"] >= preview["y"] + preview["height"]
            page.get_by_label("Project name").fill("Test storyboard")
            page.get_by_role("button", name="Create project").click()
            project = page.get_by_role("combobox", name="Project", exact=True)
            expect(project).to_contain_text("Test storyboard")
            page.get_by_role("button", name="Profile", exact=True).click()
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
            expect(identity_code).to_have_text(mola_id)
            expect(page.get_by_role("heading", name="My creations")).to_be_visible()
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
            monitor = page.get_by_role("region", name="Storyboard preview")
            expect(monitor.locator(".monitor-frame.vertical")).to_be_visible()
            assert page.locator("#storyboard-export").evaluate(
                "form => !!new FormData(form).get('project')")
            page.get_by_placeholder("Add a short caption…").fill("Opening scene")
            expect(monitor.locator(".monitor-caption")).to_have_text("Opening scene")
            choice.click()
            monitor.get_by_role("button", name="Preview scene 2").click()
            expect(monitor.get_by_role("slider")).to_have_value("4")
            monitor.get_by_role("button", name="Play preview").click()
            expect(monitor.get_by_role("button", name="Pause preview")).to_be_visible()
            monitor.get_by_role("button", name="Pause preview").click()
            ratio.select_option("16:9")
            expect(monitor.locator(".monitor-frame.vertical")).to_have_count(0)
            for width in (375, 1280):
                page.set_viewport_size({"width": width, "height": 800})
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.get_by_role("button", name="Profile", exact=True).click()
            page.once("dialog", lambda dialog: dialog.accept())
            page.get_by_role("button", name="Delete photo", exact=True).click()
            expect(page.locator(".library-image-card")).to_have_count(0)
            page.get_by_role("button", name="Studio", exact=True).click()
            expect(page.locator(".scene-row")).to_have_count(0)
            page.reload()
            project = page.get_by_role("combobox", name="Project", exact=True)
            expect(project).to_contain_text("Test storyboard")
            expect(page.get_by_role("button", name="Admin", exact=True)).to_have_count(0)
            page.locator('input[aria-label="Upload storyboard photo"]').set_input_files({
                "name": "direct.png", "mimeType": "image/png", "buffer": image.getvalue()
            })
            expect(page.locator(".scene-row")).to_have_count(1)
            expect(page.locator(".monitor-frame img")).to_have_js_property("naturalWidth", 32)
            page.get_by_role("button", name="Remove scene", exact=True).click()
            expect(page.locator(".scene-row")).to_have_count(0)
            page.get_by_role("button", name="AI Video", exact=True).click()
            page.get_by_label("Upload source image").set_input_files({
                "name": "frame.png", "mimeType": "image/png", "buffer": image.getvalue()
            })
            expect(page.get_by_alt_text("Source", exact=True)).to_be_visible()
            page.get_by_role("button", name="Remove photo").click()
            expect(page.get_by_alt_text("Source", exact=True)).to_have_count(0)
            page.once("dialog", lambda dialog: dialog.accept())
            page.get_by_role("button", name="Delete session").click()
            expect(page.get_by_placeholder("Project name")).to_be_visible()
            page.get_by_role("button", name="Wallet", exact=True).click()
            check_wallet_prices(page)
            expect(identity_code).to_have_text(mola_id)
            expect(page.get_by_role("region", name="Wallet activity")).to_contain_text("No credit activity yet")
            expect(page.get_by_role("region", name="Billing review")).to_have_count(0)
            expect(page.get_by_role("heading", name="Payment simulator")).to_have_count(0)
            contact = page.get_by_role("link", name="Contact @MOLA_Suppor_t on Telegram")
            expect(contact).to_have_attribute("href", "https://t.me/MOLA_Suppor_t")
            form = page.get_by_role("region", name="Submit a receipt")
            form.get_by_label("Payment method").select_option("wavepay")
            form.get_by_label("Transaction reference").fill("TEST-"+secrets.token_hex(6))
            form.get_by_label("Receipt screenshot").set_input_files({
                "name":"test.png", "mimeType":"image/png", "buffer":image.getvalue()})
            form.get_by_role("button", name="Submit for review").click()
            history = page.get_by_role("region", name="Payment requests")
            expect(history).to_contain_text("WavePay")
            expect(history).to_contain_text("pending")
            assert form.evaluate("el => el.scrollWidth <= el.clientWidth + 1")
            page.get_by_role("button", name="Settings", exact=True).click()
            check_eye(page, password)
            page.get_by_role("button", name="Sign out").click()
            expect(page.get_by_role("button", name="Sign in", exact=True)).to_be_visible()
            check_video_ui(browser)
        finally:
            browser.close()


if __name__ == "__main__":
    smoke()
