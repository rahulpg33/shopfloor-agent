"""Call the running API and print status code + JSON (helper for manual checks)."""

import json
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8000"


def call(method: str, path: str, body: dict | None = None) -> None:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(
        BASE + path, data=data, method=method, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=300) as response:
            status, text = response.status, response.read().decode()
    except urllib.error.HTTPError as error:  # 4xx/5xx answers still have a JSON body
        status, text = error.code, error.read().decode()
    print(f"\n{method} {path} -> HTTP {status}")
    print(json.dumps(json.loads(text), indent=2))


call("GET", "/machines?status=down")
call("POST", "/ask", {"question": "hi"})
call("POST", "/ask", {"question": "Which machines are not running right now?"})
