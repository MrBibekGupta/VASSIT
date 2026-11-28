
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from browser_modules.social_media import browser_dom


def main():
    playwright = None

    try:
        playwright, browser = browser_dom._connect()

        page = next(
            (
                tab
                for context in browser.contexts
                for tab in context.pages
                if "facebook.com" in tab.url
            ),
            None,
        )

        if page is None:
            print("ERROR: Facebook tab not found.")
            return

        page.wait_for_timeout(3000)

        print("URL:", page.url)
        print("TITLE:", page.title())
        print("\nVISIBLE INTERACTIVE ELEMENTS:")

        elements = page.locator(
            "[role='button']:visible, "
            "button:visible, "
            "a:visible, "
            "[role='textbox']:visible, "
            "[contenteditable='true']:visible"
        ).evaluate_all(
            """els => els.slice(0, 100).map(e => ({
                tag: e.tagName,
                role: e.getAttribute('role'),
                label: e.getAttribute('aria-label'),
                title: e.getAttribute('title'),
                text: (e.innerText || '').trim().slice(0, 100),
                href: e.tagName === 'A' ? e.href : ''
            }))"""
        )

        for index, element in enumerate(elements, start=1):
            print(f"{index}. {element}")

        print("\nVISIBLE INPUT FIELDS:")

        inputs = page.locator("input:visible, textarea:visible").evaluate_all(
            """els => els.map(e => ({
                type: e.type,
                name: e.name,
                placeholder: e.placeholder,
                ariaLabel: e.getAttribute('aria-label'),
                autocomplete: e.autocomplete
            }))"""
        )

        for index, item in enumerate(inputs, start=1):
            print(f"{index}. {item}")

    except Exception as error:
        print("TEST FAILED:", repr(error))

    finally:
        if playwright is not None:
            playwright.stop()


if __name__ == "__main__":
    main()
