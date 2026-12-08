import json
import time
import urllib.error
import urllib.request

UA = "job-market-etl/0.1 (+https://github.com/IamSaketKukatkar/job-market-etl)"


def fetch_json(url, retries=3, timeout=20):
    delay = 2
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            if attempt == retries:
                raise
            time.sleep(delay)
            delay *= 2
