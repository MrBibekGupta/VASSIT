"""Offline regression tests for VA Assist headline extraction."""
import importlib.util
from pathlib import Path

MODULE_PATH = Path(__file__).parent / "browser_modules" / "reading" / "reading.py"
spec = importlib.util.spec_from_file_location("va_reading_under_test", MODULE_PATH)
reading = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(reading)

HOME_HTML = '''<!doctype html><html><body>
<nav><h2>Latest News Navigation Menu</h2></nav>
<main>
<article><h2>Government announces a major new public transport policy today</h2></article>
<article><h2>Heavy rainfall disrupts flights and road travel across the country</h2></article>
<article><h2>National team prepares for upcoming international football tournament</h2></article>
<article><h2>Central bank publishes updated financial stability report this morning</h2></article>
<article><h2>Fifth story should not be included in the four headline response</h2></article>
</main>
<script type="application/ld+json">{"@type":"NewsArticle","headline":"An old featured story in metadata must not outrank the homepage list"}</script>
</body></html>'''

ARTICLE_HTML = '''<!doctype html><html><body><main><article>
<h1>Detailed report on a major policy announcement released today</h1>
<p>Story body.</p></article></main>
<script type="application/ld+json">{"@type":"NewsArticle","headline":"Structured article headline fallback must still be readable"}</script>
</body></html>'''

# Test: current homepage content wins over stale featured metadata and max is four.
reading._request_html = lambda url: (HOME_HTML, url)
items = reading.extract_headlines("https://news.example/")
assert len(items) == 4, (len(items), items)
assert "Government announces" in items[0], items
assert all("old featured story" not in x for x in items), items

# Test: JSON-LD survives cleanup and remains available on a real article page
# if the page itself lacks a sufficiently long heading.
ARTICLE_HTML_NO_HEADING = '''<!doctype html><html><body><main><article><p>Body text</p></article></main>
<script type="application/ld+json">{"@type":"NewsArticle","headline":"Structured metadata provides a fallback article title"}</script>
</body></html>'''
reading._request_html = lambda url: (ARTICLE_HTML_NO_HEADING, url)
items = reading.extract_headlines("https://news.example/2026/10/20/article/123456")
assert items and items[0] == "Structured metadata provides a fallback article title", items

# Test: read_headlines clears the previous in-memory list and does not reuse it.
real_extract_headlines = reading.extract_headlines
reading.configure(get_current_url=lambda: "https://news.example/", get_visible_page_text=lambda: "",
                  get_downloaded_page_text=lambda url: "", clean_text=None,
                  format_speech_text=lambda x: x, detect_nepali=lambda x: False)
reading._CURRENT_HEADLINES = ["Old headline that must not be repeated"]
reading._HEADLINE_INDEX = 1
reading.extract_headlines = lambda url: []
response = reading.read_headlines()
assert "could not extract current headlines" in response.lower(), response
assert reading._CURRENT_HEADLINES == [], reading._CURRENT_HEADLINES


# Test: Nepali text is returned through the existing Nepali TTS routing marker,
# and only four headline titles are included in the spoken payload.
NEPALI_HTML = '''<!doctype html><html><body><main>
<article><h2>सरकारले आज नयाँ सार्वजनिक यातायात नीति घोषणा गर्‍यो</h2></article>
<article><h2>देशभर भारी वर्षाका कारण सडक र हवाई सेवा प्रभावित</h2></article>
<article><h2>राष्ट्रिय टोली आगामी अन्तर्राष्ट्रिय प्रतियोगिताका लागि तयार</h2></article>
<article><h2>केन्द्रीय बैंकले वित्तीय स्थायित्वसम्बन्धी नयाँ प्रतिवेदन सार्वजनिक</h2></article>
<article><h2>यो पाँचौँ शीर्षक पढिने सूचीमा समावेश हुनु हुँदैन</h2></article>
</main></body></html>'''
reading.extract_headlines = real_extract_headlines
reading.configure(get_current_url=lambda: "https://news.example/", get_visible_page_text=lambda: "",
                  get_downloaded_page_text=lambda url: "", clean_text=None,
                  format_speech_text=lambda x: "READ_ALOUD_NE:" + x if any("\u0900" <= c <= "\u097f" for c in x) else "READ_ALOUD:" + x,
                  detect_nepali=lambda x: any("\u0900" <= c <= "\u097f" for c in x))
reading._request_html = lambda url: (NEPALI_HTML, url)
response = reading.read_headlines()
assert response.startswith("READ_ALOUD_NE:"), response
assert "सरकारले आज" in response, response
assert "पाँचौँ शीर्षक" not in response, response
assert response.count("।") <= 4, response

print("PASS: homepage ordering and four-item maximum")
print("PASS: JSON-LD fallback preserved for article pages")
print("PASS: stale in-memory headlines cleared on extraction failure")
print("PASS: Nepali headline response routes to existing Nepali TTS marker and caps at four")
