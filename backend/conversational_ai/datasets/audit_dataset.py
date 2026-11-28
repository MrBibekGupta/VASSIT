import json
import re
from collections import Counter

total = 0
categories = Counter()
questions = set()
responses = set()
empty_fields = 0
placeholders = 0
repetitive_starts = Counter()

with open('backend/conversational_ai/datasets/conversations.jsonl', 'r', encoding='utf-8') as f:
    for line in f:
        total += 1
        data = json.loads(line)
        cat = data.get('category')
        categories[cat] += 1
        q = data.get('user', '').strip()
        r = data.get('response', '').strip()
        g = data.get('response_guidance', '').strip()
        alts = data.get('alternative_questions', [])
        
        if not q or not r or not g or not alts:
            empty_fields += 1
        if re.search(r"\b(?:lorem ipsum|todo|placeholder|asdf|sample response)\b", r.lower()):
            print(f"Placeholder match in ID {data['id']}: {r[:80]}")
            placeholders += 1
        
        # Check first 30 chars
        repetitive_starts[r[:30]] += 1
        questions.add(q.lower())
        responses.add(r)

print(f"Total records: {total}")
print(f"Unique categories: {len(categories)}")
print(f"Categories count min/max: {min(categories.values())}/{max(categories.values())}")
print(f"Unique questions: {len(questions)}")
print(f"Unique responses: {len(responses)}")
print(f"Empty fields: {empty_fields}")
print(f"Placeholders: {placeholders}")
print("Top 5 most frequent response starts:")
for prefix, count in repetitive_starts.most_common(5):
    print(f"  '{prefix}...': {count}")
