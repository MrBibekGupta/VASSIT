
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
                if "facebook.com" in tab.url.lower()
            ),
            None,
        )

        if page is None:
            print("ERROR: Facebook tab not found.")
            return

        print("FACEBOOK:", page.url)

        controls = page.locator('[role="button"]:visible')
        found = 0

        for index in range(controls.count()):
            control = controls.nth(index)
            label = control.get_attribute("aria-label") or ""

            if label in ("Like", "Remove Like", "Unlike"):
                found += 1
                print(
                    f"Control {found}: label={label!r}, "
                    f"text={control.inner_text()!r}"
                )

        print("LIKE-RELATED CONTROLS:", found)
        print("READ-ONLY VERIFICATION COMPLETE.")

    except Exception as error:
        print("TEST FAILED:", repr(error))

    finally:
        if playwright is not None:
            playwright.stop()


if __name__ == "__main__":
    main()
