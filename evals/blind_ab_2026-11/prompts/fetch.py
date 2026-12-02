"""fetch.py URL OUT  - GET with retries (flaky TLS on this PC)."""
import sys, time, urllib.request
url, out = sys.argv[1], sys.argv[2]
last = None
for i in range(8):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "referee-blind-test/0.1", "Accept": "application/json, text/html, */*"})
        with urllib.request.urlopen(req, timeout=60) as r:
            open(out, "wb").write(r.read())
        print("ok", url, "try", i + 1); sys.exit(0)
    except Exception as e:  # noqa: BLE001
        last = e; time.sleep(2 + i)
print("FAILED", url, last); sys.exit(1)
