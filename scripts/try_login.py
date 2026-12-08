"""Lesson 5.2: log in, then look inside the token. Usage: uv run python scripts/try_login.py <username>"""

import base64
import getpass
import json
import sys
import urllib.error
import urllib.parse
import urllib.request

username = sys.argv[1]
password = getpass.getpass(f"Password for {username}: ")
form = urllib.parse.urlencode({"username": username, "password": password}).encode()

try:
    with urllib.request.urlopen("http://127.0.0.1:8000/token", data=form, timeout=30) as response:
        token = json.loads(response.read())["access_token"]
except urllib.error.HTTPError as error:
    sys.exit(f"HTTP {error.code}: {error.read().decode()}")

header, payload, signature = token.split(".")
decoded = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
print(f"Got a token with 3 parts, {len(token)} characters. First 20: {token[:20]}...")
print("Payload (readable by anyone, protected by the signature):")
print(json.dumps(decoded, indent=2))
