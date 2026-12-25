"""Browser test of the main workflow, against a running NEXUS.

    python e2e/workflow.py http://127.0.0.1:8000 [screenshot.png]

Needs: pip install playwright, then playwright install chromium
"""

import sys
import time

from playwright.sync_api import expect, sync_playwright

url = sys.argv[1]
screenshot = sys.argv[2] if len(sys.argv) > 2 else None

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1366, "height": 860})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    expect.set_options(timeout=60_000)
    page.goto(url)

    failed = page.locator(".legend .failed")
    plan_text = page.get_by_text("Average outage")
    find = page.get_by_role("button", name="Find plan")
    spare = page.get_by_label("Spare capacity")

    # Fail an asset, find a plan, compare before and after.
    page.get_by_role("button", name="PLANT1", exact=True).click()
    expect(failed).not_to_have_text("Failed 0")
    find.click()
    expect(plan_text).to_be_visible()
    row = page.get_by_label("Before and after").locator("tbody tr").first.locator("td")
    expect(row.nth(1)).not_to_have_text("…")
    expect(row.nth(2)).not_to_have_text("…")
    before, after = int(row.nth(1).inner_text()), int(row.nth(2).inner_text())
    assert after < before, f"plan did not help: {before} -> {after}"
    page.get_by_role("button", name="Show after").click()
    expect(page.get_by_text("What happened (with upgrades)")).to_be_visible()
    expect(failed).to_have_text(f"Failed {after}")
    if screenshot:
        page.screenshot(path=screenshot)

    # A plan for old settings must disappear, even if it is still being computed.
    spare.fill("1")
    expect(plan_text).to_have_count(0)
    with page.expect_response(lambda r: r.url.endswith("/optimize")
                              and r.request.method == "POST", timeout=120_000):
        find.click()
        spare.fill("0.5")
    page.wait_for_timeout(500)
    expect(plan_text).to_have_count(0)
    expect(find).to_be_enabled()

    # Copy a scenario, remove a dependency, delete the copy.
    name = f"e2e-{int(time.time())}"
    page.get_by_label("Name of copy").fill(name)
    page.get_by_role("button", name="Copy", exact=True).click()
    picker = page.get_by_label("Scenario", exact=True)
    expect(picker).to_have_value(name)
    options = page.get_by_label("Dependency").locator("option")
    expect(options.nth(1)).to_be_attached()
    count = options.count()
    page.get_by_label("Dependency").select_option(index=1)
    page.get_by_role("button", name="Remove").click()
    expect(options).to_have_count(count - 1)
    page.get_by_role("button", name="Delete scenario").click()
    expect(picker).to_have_value("default")

    assert not errors, errors
    browser.close()

print("workflow passed")
