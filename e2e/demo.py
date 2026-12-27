"""Browser test of public demo mode: locked, then unlocked with the password.

    python e2e/demo.py http://127.0.0.1:9000 PASSWORD
"""

import sys

from playwright.sync_api import expect, sync_playwright

url, password = sys.argv[1], sys.argv[2]

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1366, "height": 860})
    page.goto(url)
    copy = page.get_by_role("button", name="Copy", exact=True)
    field = page.get_by_label("Owner password")
    expect(field).to_be_visible()
    expect(copy).to_have_count(0)

    field.fill("not-the-password")
    page.get_by_role("button", name="Unlock").click()
    expect(page.locator(".error")).to_have_text("wrong password")
    expect(copy).to_have_count(0)

    field.fill(password)
    page.get_by_role("button", name="Unlock").click()
    page.get_by_label("Name of copy").fill("demo-test")
    copy.click()
    page.get_by_role("button", name="Delete scenario").click()
    expect(page.get_by_label("Scenario")).to_have_value("default")
    page.get_by_role("button", name="Lock editing").click()
    expect(field).to_be_visible()
    expect(copy).to_have_count(0)
    browser.close()

print("demo passed")
