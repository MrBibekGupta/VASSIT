"""Read-only Facebook Like-control inspection for VA Assist.

Run from the backend virtual environment while Facebook/Reels is open in the
Chrome instance connected to CDP port 9222:
    python inspect_facebook_like_controls.py

This script never clicks, likes, comments, or submits anything.
"""
from playwright.sync_api import sync_playwright

CDP_URL = "http://127.0.0.1:9222"


def main():
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(CDP_URL)
        page = next(
            (tab for context in browser.contexts for tab in context.pages
             if "facebook.com" in tab.url.lower()),
            None,
        )
        if page is None:
            print("ERROR: No Facebook tab found.")
            return

        print("FACEBOOK:", page.url)
        selectors = (
            '[role="button"][aria-label="Like" i], '
            '[role="button"][aria-label="Unlike" i], '
            '[role="button"][aria-label="Remove Like" i], '
            'button[aria-label="Like" i], '
            'button[aria-label="Unlike" i], '
            'button[aria-label="Remove Like" i], '
            '[role="button"][title="Like" i], '
            '[role="button"][title="Unlike" i], '
            '[role="button"][title="Remove Like" i]'
        )
        controls = page.locator(selectors)
        count = controls.count()
        print("Explicit Like-state controls found:", count)

        for i in range(min(count, 25)):
            control = controls.nth(i)
            try:
                if not control.is_visible():
                    continue
                print(f"\n--- CONTROL {i + 1} ---")
                print("Tag:", control.evaluate("el => el.tagName"))
                print("Label:", control.get_attribute("aria-label"))
                print("Title:", control.get_attribute("title"))
                print("Pressed:", control.get_attribute("aria-pressed"))
                print("Text:", repr(control.inner_text(timeout=1500)))
                print("Box:", control.bounding_box())
                post_text = control.evaluate("""el => {
                    let node = el, best = '';
                    for (let depth = 0; node && depth < 15; depth++, node = node.parentElement) {
                        const text = (node.innerText || '').trim();
                        if (text.length > best.length && text.length < 8000) best = text;
                        if (text.length > 100 && text.length < 5000 && /comment|share/i.test(text))
                            return text.slice(0, 1200);
                    }
                    return best.slice(0, 1200);
                }""")
                print("Post preview:", repr(post_text))
            except Exception as error:
                print("Inspection error:", repr(error))

        print("\nREAD-ONLY INSPECTION COMPLETE. No controls were clicked.")


if __name__ == "__main__":
    main()
