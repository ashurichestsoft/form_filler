import csv
import os
import re
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright


DATA = {
    "first_name": "Rohan",
    "last_name": "Kumar",
    "email": "test@admin.com",
    "message": "i want to enquiry about your services",
    "number": "1234567890",
    "subject": "Service Enquiry",
    "company": "Test Company",
    "website": "https://www.example.com",
}
# Derived — full name used when the site has a single combined name field
DATA["full_name"] = f"{DATA['first_name']} {DATA['last_name']}"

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
    url = re.sub(r"[/\\]", "_", url)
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


def get_input_url_from_row(row: dict) -> str:
    for key in ("Website", "website", "URL", "url", "Link", "link"):
        val = (row.get(key) or "").strip()
        if val:
            return val
    return ""


# ----------------------------
# CLASS: FormFiller
# ----------------------------
class FormFiller:
    def __init__(self, page):
        self.page = page
        # Track which fields have already been filled to avoid double-filling
        self._filled_selectors: set[str] = set()

    def _fill_input(self, selectors: list[str], value: str, scroll: bool = False) -> bool:
        for sel in selectors:
            loc = self.page.locator(sel)
            count = loc.count()
            for i in range(count):
                try:
                    el = loc.nth(i)
                    if not (el.is_visible() and el.is_enabled()):
                        continue
                    # Skip if already has a value (don't overwrite)
                    if el.input_value():
                        continue
                    if scroll:
                        el.scroll_into_view_if_needed()
                        self.page.wait_for_timeout(150)
                    el.fill(value)
                    # Record element ID/name so fill_remaining_inputs can skip it
                    try:
                        tag_id = el.get_attribute("id") or ""
                        tag_name = el.get_attribute("name") or ""
                        self._filled_selectors.add(f"id:{tag_id}")
                        self._filled_selectors.add(f"name:{tag_name}")
                    except Exception:
                        pass
                    return True
                except Exception:
                    continue
        return False

    def fill_name(self, first_name: str, last_name: str) -> dict:
        """
        Smart name filling that handles three common form layouts:

        1. Split fields  — separate first + last inputs  → fill each individually
        2. Full-name     — single combined input          → fill with "First Last"
        3. First only    — only a first-name field found  → fill first name there

        Returns a dict: {"first": bool, "last": bool, "full": bool}
        """
        FIRST_SELS = [
            "input[name='first_name' i]", "input[id='first_name' i]",
            "input[name='firstname' i]",  "input[id='firstname' i]",
            "input[name*='first' i]",     "input[id*='first' i]",
            "input[placeholder*='first name' i]", "input[placeholder*='first' i]",
            "input[aria-label*='first name' i]",  "input[aria-label*='first' i]",
        ]
        LAST_SELS = [
            "input[name='last_name' i]",  "input[id='last_name' i]",
            "input[name='lastname' i]",   "input[id='lastname' i]",
            "input[name='surname' i]",    "input[id='surname' i]",
            "input[name*='last' i]",      "input[id*='last' i]",
            "input[name*='surname' i]",   "input[id*='surname' i]",
            "input[placeholder*='last name' i]",  "input[placeholder*='surname' i]",
            "input[aria-label*='last name' i]",   "input[aria-label*='surname' i]",
            "input[placeholder*='Last Name' i]",
        ]
        FULL_SELS = [
            "input[name='full_name' i]",  "input[id='full_name' i]",
            "input[name='fullname' i]",   "input[id='fullname' i]",
            "input[name='your-name' i]",  "input[id='your-name' i]",
            "input[placeholder*='full name' i]",
            "input[placeholder*='your name' i]",
            "input[aria-label*='full name' i]",
            # Generic "name" — used ONLY as fallback when no split fields exist
            "input[name='name' i]",
            "input[id='name' i]",
            "input[name*='name' i]",
            "input[id*='name' i]",
            "input[placeholder*='name' i]",
        ]

        def _has_visible(selectors):
            for sel in selectors:
                loc = self.page.locator(sel)
                for i in range(loc.count()):
                    try:
                        el = loc.nth(i)
                        if el.is_visible() and el.is_enabled() and not el.input_value():
                            return True
                    except Exception:
                        pass
            return False

        has_first = _has_visible(FIRST_SELS)
        has_last  = _has_visible(LAST_SELS)
        result = {"first": False, "last": False, "full": False}

        if has_first and has_last:
            # Case 1 — split first + last name fields
            result["first"] = self._fill_input(FIRST_SELS, first_name)
            result["last"]  = self._fill_input(LAST_SELS, last_name)
        elif has_first:
            # Case 3 — only a first-name field present
            result["first"] = self._fill_input(FIRST_SELS, first_name)
        else:
            # Case 2 — single full-name (or generic "name") field
            result["full"] = self._fill_input(FULL_SELS, f"{first_name} {last_name}")

        return result

    def fill_phone(self, phone_value: str) -> bool:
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

    def fill_email(self, email_value: str) -> bool:
        selectors = [
            "input[type='email']",
            "input[name*='email' i]",
            "input[id*='email' i]",
            "input[placeholder*='email' i]",
            "input[aria-label*='email' i]",
        ]
        return self._fill_input(selectors, email_value)

    def fill_message(self, message_value: str) -> bool:
        selectors = [
            "textarea[name*='message' i]",
            "textarea[id*='message' i]",
            "textarea[placeholder*='message' i]",
            "textarea[name*='comment' i]",
            "textarea",
        ]
        return self._fill_input(selectors, message_value)

    def fill_subject(self, subject_value: str) -> bool:
        selectors = [
            "input[name*='subject' i]",
            "input[id*='subject' i]",
            "input[placeholder*='subject' i]",
            "input[aria-label*='subject' i]",
            "select[name*='subject' i]",
            "select[id*='subject' i]",
        ]
        return self._fill_input(selectors, subject_value)

    def fill_company(self, company_value: str) -> bool:
        selectors = [
            "input[name*='company' i]",
            "input[id*='company' i]",
            "input[placeholder*='company' i]",
            "input[aria-label*='company' i]",
            "input[name*='organisation' i]",
            "input[id*='organisation' i]",
            "input[placeholder*='organisation' i]",
            "input[name*='organization' i]",
            "input[id*='organization' i]",
            "input[placeholder*='organization' i]",
            "input[name*='business' i]",
            "input[id*='business' i]",
            "input[placeholder*='business' i]",
        ]
        return self._fill_input(selectors, company_value)

    def fill_website(self, website_value: str) -> bool:
        selectors = [
            "input[type='url']",
            "input[name*='website' i]",
            "input[id*='website' i]",
            "input[placeholder*='website' i]",
            "input[aria-label*='website' i]",
            "input[name*='url' i]",
            "input[id*='url' i]",
            "input[placeholder*='url' i]",
            "input[name*='web' i]",
            "input[id*='web' i]",
            "input[placeholder*='web' i]",
        ]
        return self._fill_input(selectors, website_value)

    def fill_remaining_inputs(self, fallback_value: str = "Test") -> int:
        """
        Fill any visible, enabled, empty text-like inputs that weren't
        already handled by the dedicated fill_* methods.

        Skips:
          - hidden / disabled / read-only inputs
          - inputs that already have a value
          - submit / button / checkbox / radio / file types
          - inputs whose id or name was recorded by a prior fill_* call
          - inputs that look like they belong to honeypot / spam-trap fields

        Returns the number of newly filled inputs.
        """
        SKIP_TYPES = {"submit", "button", "checkbox", "radio", "file",
                      "image", "reset", "hidden"}
        # Patterns that strongly suggest spam-trap or irrelevant fields
        HONEYPOT_PATTERN = re.compile(
            r"(honeypot|trap|bot|spam|fax|zip|postal|code|city|state|country|address)",
            re.IGNORECASE,
        )

        candidate_sel = (
            "input[type='text'], input[type='search'], "
            "input[type='tel'], input[type='number'], "
            "input:not([type])"
        )
        inputs = self.page.locator(candidate_sel)
        filled_count = 0

        for i in range(inputs.count()):
            el = inputs.nth(i)
            try:
                if not (el.is_visible() and el.is_enabled()):
                    continue

                # Skip read-only
                if el.get_attribute("readonly") is not None:
                    continue

                # Skip forbidden types
                input_type = (el.get_attribute("type") or "text").lower()
                if input_type in SKIP_TYPES:
                    continue

                # Skip if already filled
                if el.input_value():
                    continue

                # Skip if this element was already handled by a dedicated method
                el_id = el.get_attribute("id") or ""
                el_name = el.get_attribute("name") or ""
                if (
                    f"id:{el_id}" in self._filled_selectors
                    or f"name:{el_name}" in self._filled_selectors
                ):
                    continue

                # Skip honeypot / irrelevant fields
                combined = f"{el_id} {el_name} {el.get_attribute('placeholder') or ''}"
                if HONEYPOT_PATTERN.search(combined):
                    continue

                el.scroll_into_view_if_needed()
                self.page.wait_for_timeout(100)
                el.fill(fallback_value)
                filled_count += 1

            except Exception:
                continue

        return filled_count

    def click_submit(self) -> bool:
        selectors = [
            "button[type='submit']",
            "input[type='submit']",
            "input[type='button'][value*='submit' i]",
            "input[type='button'][value*='send' i]",
            "input[type='button'][value*='enquire' i]",
            "input[type='button'][value*='inquiry' i]",
            "input[type='button'][onclick*='send' i]",
            "input[type='button'][onclick*='email' i]",
            "input[type='button'][onclick*='submit' i]",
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
                except Exception:
                    continue
        return False

    def verify_submit_success(self, old_url: str, wait_seconds: int = 5) -> tuple[bool, str]:
        """
        Wait for the page to settle after submit, then check multiple signals
        to determine if the form was successfully submitted.

        Returns (is_success: bool, reason: str)
        """
        # Give AJAX / redirect time to complete — poll every 500 ms up to wait_seconds
        deadline = wait_seconds * 1000
        interval = 500
        elapsed = 0

        while elapsed < deadline:
            self.page.wait_for_timeout(interval)
            elapsed += interval

            current_url = self.page.url

            # --- Signal 1: URL changed to a different path ---
            if current_url != old_url:
                return True, f"URL changed → {current_url}"

            # --- Signal 2: success/thank-you text visible in DOM ---
            try:
                page_text = self.page.inner_text("body").lower()
            except Exception:
                page_text = ""

            SUCCESS_PHRASES = [
                "thank you", "thanks for", "message sent", "message received",
                "your message has been sent", "we have received", "we received",
                "successfully sent", "sent successfully", "form submitted",
                "submission received", "will get back", "we'll get back",
                "get back to you", "contact you soon", "be in touch",
                "enquiry received", "inquiry received", "request received",
            ]
            for phrase in SUCCESS_PHRASES:
                if phrase in page_text:
                    return True, f"Success text found: '{phrase}'"

            # --- Signal 3: a visible success/alert element appeared ---
            SUCCESS_ELEMENT_SELS = [
                ".wpcf7-mail-sent-ok",          # Contact Form 7
                ".wpcf7-response-output",        # CF7 generic
                ".gform_confirmation_message",   # Gravity Forms
                ".frm_message",                  # Formidable
                "[class*='success']",
                "[class*='thank']",
                "[class*='confirmation']",
                "[id*='success']",
                "[id*='thank']",
                "[id*='confirmation']",
                "[role='alert']",
                ".alert-success",
                ".notice-success",
                ".message-success",
            ]
            for sel in SUCCESS_ELEMENT_SELS:
                try:
                    el = self.page.locator(sel).first
                    if el.is_visible():
                        txt = (el.inner_text() or "").strip()[:80]
                        return True, f"Success element visible ({sel}): {txt!r}"
                except Exception:
                    pass

            # --- Signal 4: form disappeared (AJAX replaced it with confirmation) ---
            try:
                form_count = self.page.locator("form").count()
                if form_count == 0:
                    return True, "Form disappeared after submit (AJAX confirmation)"
            except Exception:
                pass

        # Timed out — one final check
        try:
            page_text = self.page.inner_text("body").lower()
        except Exception:
            page_text = ""

        SUCCESS_PHRASES = [
            "thank you", "thanks for", "message sent", "message received",
            "your message has been sent", "we have received", "we received",
            "successfully sent", "sent successfully", "form submitted",
            "submission received", "will get back", "we'll get back",
            "get back to you", "contact you soon", "be in touch",
            "enquiry received", "inquiry received", "request received",
        ]
        for phrase in SUCCESS_PHRASES:
            if phrase in page_text:
                return True, f"Success text found (final check): '{phrase}'"

        return False, "No success signal detected after timeout"


# ----------------------------
# MAIN
# ----------------------------
os.makedirs(SCREENSHOT_DIR, exist_ok=True)

with (
    open(INPUT_CSV, "r", newline="", encoding="utf-8") as fin,
    open(SUCCESS_CSV, "w", newline="", encoding="utf-8") as fsucc,
    open(FAILED_CSV, "w", newline="", encoding="utf-8") as ffail,
):
    reader = csv.DictReader(fin)

    success_writer = csv.DictWriter(
        fsucc,
        fieldnames=[
            "input_url", "final_contact_url",
            "first_name_filled", "last_name_filled", "full_name_filled",
            "email_filled", "phone_filled", "message_filled",
            "subject_filled", "company_filled", "website_filled",
            "extra_filled", "submit_clicked", "success_reason",
        ],
    )
    success_writer.writeheader()

    failed_writer = csv.DictWriter(
        ffail,
        fieldnames=["input_url", "last_tried_url", "error", "screenshot"],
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
                    raise ValueError("Invalid URL")

                success = False
                last_error = ""
                final_contact_url = ""

                for path in CONTACT_PATHS:
                    test_url = domain + path
                    final_contact_url = test_url
                    print(f"🔍 Trying: {test_url}")

                    # Reset filler state for each new page attempt
                    filler._filled_selectors.clear()

                    try:
                        page.goto(test_url, wait_until="domcontentloaded", timeout=20000)
                        page.wait_for_timeout(2000)
                    except Exception as e:
                        last_error = f"Failed load: {e}"
                        continue

                    if page.locator("input, textarea").count() == 0:
                        last_error = "No input fields found on this page"
                        continue

                    # Fill known fields first
                    name_result = filler.fill_name(DATA["first_name"], DATA["last_name"])
                    email_ok   = filler.fill_email(DATA["email"])
                    phone_ok   = filler.fill_phone(DATA["number"])
                    msg_ok     = filler.fill_message(DATA["message"])
                    subject_ok = filler.fill_subject(DATA["subject"])
                    company_ok = filler.fill_company(DATA["company"])
                    website_ok = filler.fill_website(DATA["website"])

                    # Fill any remaining unfilled text inputs with a generic value
                    extra_filled = filler.fill_remaining_inputs(fallback_value="Test")

                    print(
                        f"  - Name(first={name_result['first']}, last={name_result['last']}, "
                        f"full={name_result['full']}), Email: {email_ok}, "
                        f"Phone: {phone_ok}, Message: {msg_ok}, "
                        f"Subject: {subject_ok}, Company: {company_ok}, "
                        f"Website: {website_ok}, Extra fields filled: {extra_filled}"
                    )

                    if not email_ok or not msg_ok:
                        last_error = "Required fields not filled (email/message)"
                        continue

                    old_url = page.url
                    print(f"   🔁 old_url = {old_url}")
                    submit_ok = filler.click_submit()
                    print(f"   🖱️ submit_ok = {submit_ok}")

                    if not submit_ok:
                        last_error = "Submit not found / not clickable"
                        continue

                    is_submitted, submit_reason = filler.verify_submit_success(old_url, wait_seconds=5)
                    print(f"   🔁 new_url = {page.url}")
                    print(f"   {'✅' if is_submitted else '❌'} is_submitted = {is_submitted} | {submit_reason}")

                    if is_submitted:
                        success_writer.writerow({
                            "input_url": input_url,
                            "final_contact_url": test_url,
                            "first_name_filled": name_result["first"],
                            "last_name_filled": name_result["last"],
                            "full_name_filled": name_result["full"],
                            "email_filled": email_ok,
                            "phone_filled": phone_ok,
                            "message_filled": msg_ok,
                            "subject_filled": subject_ok,
                            "company_filled": company_ok,
                            "website_filled": website_ok,
                            "extra_filled": extra_filled,
                            "submit_clicked": submit_ok,
                            "success_reason": submit_reason,
                        })
                        fsucc.flush()   # write to disk immediately
                        success = True
                        break
                    else:
                        last_error = f"Submit clicked but no confirmation — {submit_reason}"

                if not success:
                    screenshot_path = save_failed_screenshot(
                        page, final_contact_url or input_url
                    )
                    failed_writer.writerow({
                        "input_url": input_url,
                        "last_tried_url": final_contact_url,
                        "error": last_error or "Unknown error",
                        "screenshot": screenshot_path,
                    })
                    ffail.flush()   # write to disk immediately

            except Exception as e:
                screenshot_path = save_failed_screenshot(page, input_url)
                failed_writer.writerow({
                    "input_url": input_url,
                    "last_tried_url": "",
                    "error": str(e),
                    "screenshot": screenshot_path,
                })
                ffail.flush()   # write to disk immediately

            finally:
                page.close()

        browser.close()

print("\n🏁 DONE!")
print(f"✅ Success saved: {SUCCESS_CSV}")
print(f"❌ Failed saved: {FAILED_CSV}")
print(f"📸 Screenshots folder: {SCREENSHOT_DIR}")