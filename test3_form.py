import csv
import os
import re
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright


DATA = {
    "name": "Rohan Kumar",
    "email": "test@admin.com",
    "message": "i want to enquiry about your services",
    "number": "1234567890"
}

CONTACT_PATHS = [
    "/contact", "/contact-us", "/contactus",
    "/get-in-touch", "/support", "/help",
    "/reach-us", "/contact.html"
]

INPUT_CSV = input("Enter input CSV path: ").strip()
SUCCESS_CSV = "success.csv"
FAILED_CSV = "failed.csv"
SCREENSHOT_DIR = "failed_screenshots"


# ----------------------------
# Helpers
# ----------------------------
def root_domain(url: str):
    url = (url or "").strip()
    if not url or url.upper() == "N/A":
        return None

    if not url.startswith("http"):
        url = "https://" + url

    parsed = urlparse(url)
    if not parsed.netloc:
        return None

    return f"{parsed.scheme}://{parsed.netloc}"


def safe_filename_from_url(url: str):
    url = (url or "").strip()
    url = url.replace("https://", "").replace("http://", "")
    url = url.replace("/", "_")
    url = re.sub(r"[^a-zA-Z0-9_\-\.]", "_", url)
    return url[:120]


def save_failed_screenshot(page, url: str):
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)
    name = safe_filename_from_url(url)
    path = os.path.join(SCREENSHOT_DIR, f"{name}.png")

    try:
        page.wait_for_timeout(1000)
        page.screenshot(path=path, full_page=True)
        return path
    except Exception as e:
        return f"Screenshot failed: {e}"


def get_input_url_from_row(row: dict):
    return (
        (row.get("Website") or "")
        or (row.get("website") or "")
        or (row.get("URL") or "")
        or (row.get("url") or "")
        or (row.get("Link") or "")
        or (row.get("link") or "")
    ).strip()


# ----------------------------
# CLASS: FormFiller
# ----------------------------
class FormFiller:
    def __init__(self, page):
        self.page = page

    def fill_name(self, name_value: str):
        selectors = [
            "input[name*='name' i]",
            "input[id*='name' i]",
            "input[placeholder*='name' i]",
            "input[name*='first' i]",
            "input[id*='first' i]",
            "input[placeholder*='first' i]",
        ]
        return self._fill_input(selectors, name_value)

    def fill_phone(self, phone_value: str):
        selectors = [
            "input[type='tel']",
            "input[name*='phone' i]",
            "input[id*='phone' i]",
            "input[placeholder*='phone' i]",
            "input[name*='mobile' i]",
            "input[id*='mobile' i]",
            "input[placeholder*='mobile' i]",
            "input[name*='contact' i]",
            "input[id*='contact' i]",
            "input[placeholder*='contact' i]",
            "input[name*='number' i]",
            "input[id*='number' i]",
            "input[placeholder*='number' i]",
        ]
        return self._fill_input(selectors, phone_value, scroll=True)

    def fill_email(self, email_value: str):
        selectors = [
            "input[type='email']",
            "input[name*='email' i]",
            "input[id*='email' i]",
            "input[placeholder*='email' i]",
            "input[aria-label*='email' i]",
        ]
        return self._fill_input(selectors, email_value)

    def fill_message(self, message_value: str):
        selectors = [
            "textarea[name*='message' i]",
            "textarea[id*='message' i]",
            "textarea[placeholder*='message' i]",
            "textarea[name*='comment' i]",
            "textarea",
        ]
        return self._fill_input(selectors, message_value)

    def click_submit(self):
        selectors = [
        "button[type='submit']",
        "input[type='submit']",

        # ⭐ Important for: <input type="button" value="SUBMIT">
        "input[type='button'][value*='submit' i]",
        "input[type='button'][value*='send' i]",
        "input[type='button'][value*='enquire' i]",
        "input[type='button'][value*='inquiry' i]",

        # ⭐ onclick basedlk
        "input[type='button'][onclick*='send' i]",
        "input[type='button'][onclick*='email' i]",
        "input[type='button'][onclick*='submit' i]",

        # Text based buttons
        "button:has-text('Submit')",
        "button:has-text('SUBMIT')",
        "button:has-text('Send')",
        "button:has-text('Send Message')",
        "button:has-text('Enquire')",
        "button:has-text('Inquiry')",
        "button:has-text('Contact')",
    ]


        for sel in selectors:
            btn = self.page.locator(sel)
            for i in range(btn.count()):
                try:
                    el = btn.nth(i)
                    if el.is_visible() and el.is_enabled():
                        el.scroll_into_view_if_needed()
                        self.page.wait_for_timeout(200)
                        el.click()
                        return True
                except:
                    continue
        return False

    def verify_submit_success(self, old_url: str, wait_seconds: int = 5):
        # 3-5 sec wait after submit
        self.page.wait_for_timeout(wait_seconds * 1000)

        new_url = self.page.url
        url_changed = (new_url != old_url)

        # optional: page text bhi check kar lo
        try:
            page_text = self.page.content().lower()
        except:
            page_text = ""

        success_texts = [
            "thank you",
            "message sent",
            "your message has been sent",
            "we received",
            "success",
            "submitted",
            "thank",
            "sent successfully",
        ]

        text_success = any(t in page_text for t in success_texts)

        return url_changed or text_success

    # ----------------------------
    # Internal helper
    # ----------------------------
    def _fill_input(self, selectors, value: str, scroll: bool = False):
        for sel in selectors:
            loc = self.page.locator(sel)
            for i in range(loc.count()):
                try:
                    el = loc.nth(i)
                    if el.is_visible() and el.is_enabled():
                        if scroll:
                            el.scroll_into_view_if_needed()
                            self.page.wait_for_timeout(200)

                        el.fill(value)
                        return True
                except:
                    continue
        return False


# ----------------------------
# MAIN
# ----------------------------
os.makedirs(SCREENSHOT_DIR, exist_ok=True)

with open(INPUT_CSV, "r", newline="", encoding="utf-8") as fin, \
     open(SUCCESS_CSV, "w", newline="", encoding="utf-8") as fsucc, \
     open(FAILED_CSV, "w", newline="", encoding="utf-8") as ffail:

    reader = csv.DictReader(fin)

    success_writer = csv.DictWriter(
        fsucc,
        fieldnames=[
            "input_url",
            "final_contact_url",
            "name_filled",
            "email_filled",
            "phone_filled",
            "message_filled",
            "submit_clicked",
        ]
    )
    success_writer.writeheader()

    failed_writer = csv.DictWriter(
        ffail,
        fieldnames=[
            "input_url",
            "last_tried_url",
            "error",
            "screenshot"
        ]
    )
    failed_writer.writeheader()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)

        for row in reader:
            input_url = get_input_url_from_row(row)

            if not input_url:
                continue

            print("\n" + "=" * 70)
            print(f"🌐 Working on: {input_url}")

            page = browser.new_page()
            filler = FormFiller(page)

            try:
                domain = root_domain(input_url)
                if not domain:
                    raise Exception("Invalid URL")

                success = False
                last_error = ""
                final_contact_url = ""

                for path in CONTACT_PATHS:
                    test_url = domain + path
                    final_contact_url = test_url

                    print(f"🔍 Trying: {test_url}")

                    try:
                        page.goto(test_url, wait_until="domcontentloaded", timeout=20000)
                        page.wait_for_timeout(2000)
                    except Exception as e:
                        last_error = f"Failed load: {e}"
                        continue

                    if page.locator("input, textarea").count() == 0:
                        last_error = "No input fields found on this page"
                        continue

                    # Fill fields
                    name_ok = filler.fill_name(DATA["name"])
                    email_ok = filler.fill_email(DATA["email"])
                    phone_ok = filler.fill_phone(DATA["number"])
                    msg_ok = filler.fill_message(DATA["message"])
                    print(f"  - Name filled: {name_ok}, Email filled: {email_ok}, Phone filled: {phone_ok}, Message filled: {msg_ok}")

                    # Required fields check
                    if not email_ok or not msg_ok:
                        last_error = "Required fields not filled (email/message)"
                        continue

                    # Submit click
                    old_url = page.url
                    print(f"   🔁 old_url = {old_url}")
                    submit_ok = filler.click_submit()
                    print(f"   🖱️ submit_ok = {submit_ok}")

                    if not submit_ok:
                        last_error = "Submit not found / not clickable"
                        continue

                    # Wait 3-5 sec and verify URL change / success text
                    is_submitted = filler.verify_submit_success(old_url, wait_seconds=5)
                    print(f"   🔁 new_url = {page.url}")
                    print(f"   ✅ is_submitted = {is_submitted}")

                    if is_submitted:
                        success_writer.writerow({
                            "input_url": input_url,
                            "final_contact_url": test_url,
                            "name_filled": name_ok,
                            "email_filled": email_ok,
                            "phone_filled": phone_ok,
                            "message_filled": msg_ok,
                            "submit_clicked": submit_ok,
                        })
                        success = True
                        break
                    else:
                        last_error = "Submit clicked but no confirmation (url/text)"
                        continue

                if not success:
                    screenshot_path = save_failed_screenshot(page, final_contact_url or input_url)

                    failed_writer.writerow({
                        "input_url": input_url,
                        "last_tried_url": final_contact_url,
                        "error": last_error or "Unknown error",
                        "screenshot": screenshot_path
                    })

            except Exception as e:
                screenshot_path = save_failed_screenshot(page, input_url)

                failed_writer.writerow({
                    "input_url": input_url,
                    "last_tried_url": "",
                    "error": str(e),
                    "screenshot": screenshot_path
                })

            page.close()

        browser.close()

print("\n🏁 DONE!")
print(f"✅ Success saved: {SUCCESS_CSV}")
print(f"❌ Failed saved: {FAILED_CSV}")
print(f"📸 Screenshots folder: {SCREENSHOT_DIR}")
