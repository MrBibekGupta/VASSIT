from backend import dispatcher, browser_control
from backend.browser_modules.search_engine import search_engine

opened_log = []
def mock_open_url(url, site='', query='', *args, **kwargs):
    opened_log.append(url)
    return True

browser_control.open_url = mock_open_url
search_engine.set_open_url_callback(mock_open_url)

# Setup active session with 5 results
dispatcher.execute_command('Search the web for Python tutorials')
session = search_engine.get_active_search_session()
r = session['results']

test_cases = [
    ('Open first result', 1),
    ('Open second result', 2),
    ('Open result number three', 3),
    ('Open result 4', 4),
    ('Open the fifth website', 5),
    ('Open number two', 2),
    ('Click result number five', 5),
    ('Visit the third link', 3),
    ('पहिलो नतिजा खोल्नुहोस्', 1),
    ('दोस्रो नतिजा खोल्नुहोस्', 2),
]

print('Testing 10 Result Selection Intents:')
print('-' * 60)
for phrase, expected_num in test_cases:
    opened_log.clear()
    ok, msg = dispatcher.execute_command(phrase)
    opened = opened_log[-1] if opened_log else None
    expected_url = r[expected_num - 1]['url']
    assert opened == expected_url, f"Failed for '{phrase}': opened {opened} != expected {expected_url}"
    print(f"[PASS] {phrase:30} -> Result #{expected_num} ({opened[:35]})")

print('\nTesting Invalid Selection (Result Eight):')
opened_log.clear()
ok8, msg8 = dispatcher.execute_command('Open result eight')
print('Response for result eight:', ok8, msg8)
assert len(opened_log) == 0, 'Must NOT open any URL for invalid result 8'
assert 'only 5 results' in msg8.lower() or 'choose a result from 1 to 5' in msg8.lower()
print('[PASS] Invalid selection correctly rejected!')

print('\nTesting Generic Searches do NOT trigger result selection:')
for q in ['Search Python tutorials', 'Search Balen Shah', 'Search machine learning', 'Find restaurants']:
    classified = dispatcher.intent_engine.classify_intent(q)
    assert classified['intent'] != 'open_search_result', f"Generic query '{q}' wrongly classified as result selection!"
    print(f"[PASS] {q:30} -> Intent: {classified['intent']}")

print('\nALL INTENT TESTS COMPLETED SUCCESSFULLY!')
