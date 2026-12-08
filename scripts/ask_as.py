"""Log in as a user, then ask the agent one question through the API.

Usage: uv run python scripts/ask_as.py <username> "<question>"
"""

import getpass
import json
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:8000"


def post(path: str, data: bytes, headers: dict) -> tuple[int, dict]:
    request = urllib.request.Request(BASE + path, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=300) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read())


username, question = sys.argv[1], sys.argv[2]
password = getpass.getpass(f"Password for {username}: ")

status, body = post(
    "/token",
    urllib.parse.urlencode({"username": username, "password": password}).encode(),
    {"Content-Type": "application/x-www-form-urlencoded"},
)
if status != 200:
    sys.exit(f"Login failed: HTTP {status} {body}")

status, body = post(
    "/ask",
    json.dumps({"question": question}).encode(),
    {"Content-Type": "application/json", "Authorization": f"Bearer {body['access_token']}"},
)
print(f"\n[{username}] {question}\n-> HTTP {status}")
print(json.dumps(body, indent=2))

with open("last-output.txt", "a", encoding="utf-8") as log:  # keep a copy for review (file is gitignored)
    log.write(f"\n[{username}] {question}\n-> HTTP {status}\n{json.dumps(body, indent=2)}\n")
