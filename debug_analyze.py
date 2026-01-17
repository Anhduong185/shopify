"""
Find runParams in HTML
"""
import re
import os
from pathlib import Path

# Check for debug file in CWD then APPDATA
debug_file = Path('debug_page.html')
if not debug_file.exists():
    appdata = os.environ.get('APPDATA', os.path.expanduser('~'))
    debug_file = Path(appdata) / 'ShopifyBatchTool' / 'data' / 'images' / 'debug_page.html'

if not debug_file.exists():
    print(f"❌ debug_page.html not found in CWD or {debug_file}")
    exit(1)

print(f"📂 Analyzing: {debug_file}")
with open(debug_file, 'r', encoding='utf-8') as f:
    html = f.read()

# Find runParams
idx = html.find('runParams')
if idx > 0:
    print("Found runParams at index:", idx)
    print("Context:", repr(html[idx-20:idx+200]))
else:
    print("runParams not found")

# Try finding any JSON-like structure with product properties
print("\n--- Searching for property patterns ---")
patterns_to_try = [
    ('Brand', r'"Brand"\s*:\s*"([^"]+)"'),
    ('Material', r'"Material"\s*:\s*"([^"]+)"'),
    ('Color', r'"Color"\s*:\s*"([^"]+)"'),
    ('Type', r'"Type"\s*:\s*"([^"]+)"'),
    ('Size', r'"Size"\s*:\s*"([^"]+)"'),
]

for name, pattern in patterns_to_try:
    matches = re.findall(pattern, html)
    if matches:
        print(f"  {name}: {matches[:3]}")
