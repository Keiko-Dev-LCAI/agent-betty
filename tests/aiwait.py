"""Wait for an AI job the same way the browser does. Tests do not run the model inline."""

import json
import time


class Done:
    def __init__(self, result: dict):
        self._result = result if isinstance(result, dict) else {}
        self.status_code = 200
        self.text = json.dumps(self._result)

    def json(self):
        return self._result


class Failed(Done):
    """A failed job keeps the result fields and shows that the job failed."""

    def __init__(self, result: dict):
        body = dict(result if isinstance(result, dict) else {})
        body["status"] = "failed"
        super().__init__(body)


def finish(client, response, headers, tries: int = 400):
    """Return the job result when the route queued one. Leave 4xx responses alone."""
    if response.status_code != 200:
        return response
    try:
        body = response.json()
    except Exception:
        return response
    if not isinstance(body, dict) or not body.get("ai_job"):
        return response
    job = body["ai_job"]
    last = response
    for _ in range(tries):
        last = client.get(f"/api/ai-jobs/{job}", headers=headers)
        if last.status_code != 200:
            return last
        row = last.json()
        if row.get("status") == "failed":
            return Failed(row.get("result") or {})
        if row.get("status") == "done":
            return Done(row.get("result") or {})
        time.sleep(0.02)
    raise AssertionError(f"AI job {job} did not finish")
