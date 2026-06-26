"""
WordPress App Password Creator
Reads sites from sites.csv, creates App Passwords via WP admin UI.
Writes app_password back into sites.csv. Skips rows that already have one.
"""

import csv
import sys
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright, Page, TimeoutError as PWTimeout

APP_NAME = "REST API"
SITES_FILE = "sites.csv"
HEADLESS = True  # Set False to watch the browser
TIMEOUT_MS = 15_000


async def login(page: Page, url: str, username: str, password: str) -> bool:
    login_url = url.rstrip("/") + "/wp-login.php"
    try:
        await page.goto(login_url, timeout=TIMEOUT_MS)
        await page.fill("#user_login", username)
        await page.fill("#user_pass", password)
        await page.click("#wp-submit")
        await page.wait_for_url("**/wp-admin/**", timeout=TIMEOUT_MS)
        return True
    except PWTimeout:
        print(f"  [FAIL] Login timeout: {url}")
        return False
    except Exception as e:
        print(f"  [FAIL] Login error: {url} — {e}")
        return False


async def create_app_password(page: Page, url: str) -> tuple[str | None, bool]:
    """Returns (password, is_unsupported). is_unsupported=True when WP < 5.6."""
    profile_url = url.rstrip("/") + "/wp-admin/profile.php"
    try:
        await page.goto(profile_url, timeout=TIMEOUT_MS)

        name_input = page.locator("#new_application_password_name")
        if not await name_input.is_visible():
            print(f"  [OLD]  App Passwords not supported (WP < 5.6 or feature disabled): {url}")
            return None, True

        await name_input.fill(APP_NAME)
        await page.click("#do_new_application_password")

        password_el = page.locator("#new-application-password-value")
        await password_el.wait_for(timeout=TIMEOUT_MS)
        generated = await password_el.input_value()
        return generated.strip(), False

    except PWTimeout:
        print(f"  [FAIL] App Password form timeout: {url}")
        return None, False
    except Exception as e:
        print(f"  [FAIL] App Password error: {url} — {e}")
        return None, False


async def process_site(browser, row: dict) -> None:
    url = row["url"].strip()
    username = row["username"].strip()
    password = row["password"].strip()

    if row.get("app_password", "").strip():
        print(f"  [SKIP] {url} — app_password already set")
        return

    if row.get("wp_old_version", "").strip():
        print(f"  [SKIP] {url} — marked as WP < 5.6")
        return

    print(f"Processing: {url}")

    context = await browser.new_context()
    page = await context.new_page()

    try:
        if not await login(page, url, username, password):
            return

        app_password, is_unsupported = await create_app_password(page, url)
        if is_unsupported:
            row["wp_old_version"] = "yes"
        elif app_password:
            row["app_password"] = app_password
            print(f"  [OK]   {url} → {app_password}")
    finally:
        await context.close()


def save_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


async def main():
    sites_path = Path(SITES_FILE)
    if not sites_path.exists():
        print(f"Error: {SITES_FILE} not found.")
        sys.exit(1)

    with open(sites_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames or []
        sites = list(reader)

    if "app_password" not in fieldnames:
        fieldnames = list(fieldnames) + ["app_password"]
        for row in sites:
            row.setdefault("app_password", "")

    if "wp_old_version" not in fieldnames:
        fieldnames = list(fieldnames) + ["wp_old_version"]
        for row in sites:
            row.setdefault("wp_old_version", "")

    pending = [r for r in sites if not r.get("app_password", "").strip() and not r.get("wp_old_version", "").strip()]
    print(f"Found {len(sites)} site(s), {len(pending)} to process.\n")

    if not pending:
        print("All sites already have app_password. Nothing to do.")
        return

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=HEADLESS)
        for row in sites:
            await process_site(browser, row)
        await browser.close()

    save_csv(sites_path, sites, fieldnames)

    ok = sum(1 for r in sites if r.get("app_password", "").strip())
    old = sum(1 for r in sites if r.get("wp_old_version", "").strip())
    print(f"\nDone. {ok}/{len(sites)} sites have app_password, {old} marked as WP < 5.6.")
    print(f"Updated: {sites_path.resolve()}")


if __name__ == "__main__":
    asyncio.run(main())