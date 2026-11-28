
from playwright.sync_api import sync_playwright

CDP_URL = "http://127.0.0.1:9222"


def main():
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(CDP_URL)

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
            print("ERROR: No Facebook tab found.")
            return

        print("URL:", page.url)

        result = page.locator(
            '[role="button"][aria-label="Like"]'
        ).evaluate_all(
            """elements => elements.slice(0, 5).map((el, index) => {
                const ancestors = [];
                let node = el;

                for (let depth = 0; node && depth < 12; depth++, node = node.parentElement) {
                    ancestors.push({
                        depth,
                        tag: node.tagName,
                        role: node.getAttribute('role'),
                        label: node.getAttribute('aria-label'),
                        testid: node.getAttribute('data-testid'),
                        text: (node.innerText || '').trim().slice(0, 700)
                    });
                }

                return {
                    index: index + 1,
                    button: {
                        tag: el.tagName,
                        label: el.getAttribute('aria-label'),
                        text: (el.innerText || '').trim()
                    },
                    ancestors
                };
            })"""
        )

        for item in result:
            print(f"\n===== LIKE CONTROL {item['index']} =====")
            print("Button:", item["button"])
            for ancestor in item["ancestors"]:
                print(ancestor)

        print("\nREAD-ONLY INSPECTION COMPLETE. No controls were clicked.")


if __name__ == "__main__":
    main()
