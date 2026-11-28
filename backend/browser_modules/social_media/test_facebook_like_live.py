
import re
import time
from playwright.sync_api import sync_playwright

CDP_URL = "http://127.0.0.1:9222"
POST_ANCESTOR_XPATH = "xpath=ancestor::div[9]"
LIKE_STATE_SELECTOR = (
    '[role="button"][aria-label="Like"], '
    '[role="button"][aria-label="Unlike"], '
    '[role="button"][aria-label="Remove Like"]'
)


def normalize(text):
    return " ".join((text or "").split())


def get_post_scope(control):
    """Find the post container used by the existing Facebook diagnostics."""
    return control.locator(POST_ANCESTOR_XPATH)


def get_post_text(control):
    try:
        return get_post_scope(control).inner_text(timeout=2000)
    except Exception:
        return ""


def make_signature(post_text):
    """Choose a distinctive visible line to identify the post after rerender."""
    ignored = {
        "facebook",
        "see original",
        "rate this translation",
        "see more",
        "follow",
        "like",
        "comment",
        "share",
    }

    for line in (line.strip() for line in post_text.splitlines()):
        cleaned = normalize(line)
        if not cleaned or cleaned.lower() in ignored:
            continue
        if re.fullmatch(r"[\d.,KkMm]+", cleaned):
            continue
        if len(cleaned) >= 8:
            return cleaned[:120]

    return ""


def find_post_state(page, signature):
    """
    Re-find the post's reaction control from the current DOM.
    Returns 'liked', 'not_liked', or None if it cannot be identified.
    """
    controls = page.locator(LIKE_STATE_SELECTOR)

    try:
        count = min(controls.count(), 200)
    except Exception:
        return None

    for index in range(count):
        control = controls.nth(index)

        try:
            if not control.is_visible():
                continue

            post_text = get_post_text(control)
            if not post_text or signature.casefold() not in post_text.casefold():
                continue

            label = (
                control.get_attribute("aria-label") or ""
            ).strip().casefold()

            if label in {"unlike", "remove like"}:
                return "liked"

            if label == "like":
                return "not_liked"

        except Exception:
            continue

    return None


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

        print("FACEBOOK:", page.url)

        controls = page.locator('[role="button"][aria-label="Like"]')
        candidates = []

        try:
            count = min(controls.count(), 200)
        except Exception as error:
            print("ERROR: Could not inspect Facebook controls:", repr(error))
            return

        for index in range(count):
            control = controls.nth(index)

            try:
                if not control.is_visible() or not control.is_enabled():
                    continue

                post_text = get_post_text(control)
                signature = make_signature(post_text)

                if not post_text or not signature:
                    print("Skipping a Like control with no identifiable post.")
                    continue

                candidates.append({
                    "signature": signature,
                    "post_text": post_text,
                })

                print(f"\nCandidate {len(candidates)}")
                print("Post preview:", post_text[:500])
                print("Post signature:", signature)
                print(
                    "Like count text:",
                    control.inner_text(timeout=1000),
                )

            except Exception as error:
                print("Skipping candidate:", repr(error))

        if not candidates:
            print("No visible unliked Like controls found.")
            print("No action performed.")
            return

        choice = input(
            "\nChoose the candidate number to like (0 cancels): "
        ).strip()

        if not choice.isdigit() or int(choice) == 0:
            print("Cancelled. No action performed.")
            return

        index = int(choice) - 1
        if index < 0 or index >= len(candidates):
            print("Invalid selection. No action performed.")
            return

        selected = candidates[index]
        signature = selected["signature"]

        print("\nSELECTED POST:")
        print(selected["post_text"][:1000])
        print("\nPost signature:", signature)

        confirm = input(
            "\nType LIKE to confirm this exact post, "
            "or anything else to cancel: "
        ).strip()

        if confirm != "LIKE":
            print("Cancelled. No click performed.")
            return

        # Re-find the selected control immediately before clicking.
        # Do not reuse the original locator after Facebook rerenders.
        current_controls = page.locator(
            '[role="button"][aria-label="Like"]'
        )
        target = None

        try:
            current_count = min(current_controls.count(), 200)
        except Exception as error:
            print("Could not recheck the live controls:", repr(error))
            return

        for i in range(current_count):
            control = current_controls.nth(i)

            try:
                if not control.is_visible() or not control.is_enabled():
                    continue

                post_text = get_post_text(control)
                if signature.casefold() in post_text.casefold():
                    target = control
                    break
            except Exception:
                continue

        if target is None:
            current_state = find_post_state(page, signature)

            if current_state == "liked":
                print(
                    "VERIFIED: The selected post is already liked. "
                    "No additional click was sent."
                )
            else:
                print(
                    "NOT VERIFIED: Could not safely re-identify the "
                    "selected post. No click was sent."
                )
            return

        try:
            target.click(timeout=5000)
            print("Click dispatched. Rechecking the selected post...")
        except Exception as error:
            print("Click failed:", repr(error))
            print("Check Facebook manually before retrying.")
            return

        # Facebook may replace the post DOM after a reaction.
        # Poll by signature and inspect the current accessible label.
        deadline = time.monotonic() + 10
        last_state = None

        while time.monotonic() < deadline:
            try:
                last_state = find_post_state(page, signature)
                if last_state == "liked":
                    print(
                        "VERIFIED: The selected post now exposes "
                        "a liked-state control."
                    )
                    break

                if last_state == "not_liked":
                    # It may take time for the UI to update.
                    time.sleep(0.5)
                    continue

                time.sleep(0.5)
            except Exception:
                time.sleep(0.5)

        else:
            print("NOT VERIFIED: Could not confirm the selected post's state.")
            print("Last detected state:", last_state)
            print("Inspect Facebook manually; do not assume success.")

        print("Test complete.")


if __name__ == "__main__":
    main()
