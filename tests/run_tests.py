"""Run the real workflow inside n8n against made-up Jira data and check each email.

Usage:  python tests/run_tests.py ["path/to/workflow.json"] [--keep]
Needs Docker and Python 3.9+. No Jira or Gmail account.
"""
import argparse
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from fake_jira import ME
from scenarios import DAY, SCENARIOS

TESTS = Path(__file__).resolve().parent
WORK = TESTS / ".work"
N8N = "http://127.0.0.1:5679"
JIRA = "http://127.0.0.1:8099"
MAIL = "http://127.0.0.1:8025"
WORKFLOW_ID = "jiraSummaryTest1"


def compose(*args, check=True):
    command = ["docker", "compose", "-f", str(TESTS / "compose.test.yaml"), *args]
    return subprocess.run(command, check=check, capture_output=True, text=True, encoding="utf-8")


def http(url, method="GET", body=None, timeout=120):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()


def wait_for(url, seconds=120):
    end = time.time() + seconds
    while time.time() < end:
        try:
            if http(url, timeout=3)[0] == 200:
                return
        except OSError:
            pass
        time.sleep(1)
    sys.exit(f"Timed out waiting for {url}")


def prepare(path):
    """Point a copy of the workflow at the fake Jira and the local mail catcher."""
    text = path.read_text(encoding="utf-8")
    text = re.sub(r"https://[A-Za-z0-9-]+\.atlassian\.net", "http://fakejira:8080", text)
    text = re.sub(r"\d{6}:[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}|YOUR_ACCOUNT_ID", ME, text)
    workflow = json.loads(text)
    workflow["id"] = WORKFLOW_ID
    for node in workflow["nodes"]:
        kind = node["type"]
        if kind in ("n8n-nodes-base.jira", "n8n-nodes-base.httpRequest"):
            node["credentials"] = {"jiraSoftwareCloudApi": {"id": "testJira", "name": "Test Jira"}}
        elif kind == "n8n-nodes-base.gmail":
            old = node["parameters"]
            node["type"] = "n8n-nodes-base.emailSend"
            node["typeVersion"] = 2.1
            node["parameters"] = {
                "fromEmail": "report@example.com",
                "toEmail": "tester@example.com",
                "subject": old["subject"],
                "emailFormat": "html",
                "html": old["message"],
                "options": {},
            }
            node["credentials"] = {"smtp": {"id": "testSmtp", "name": "Test SMTP"}}
        elif kind == "n8n-nodes-base.webhook":
            node["parameters"]["responseMode"] = "lastNode"  # reply only when the run has finished
    credentials = [
        {"id": "testJira", "name": "Test Jira", "type": "jiraSoftwareCloudApi",
         "data": {"email": "tester@example.com", "apiToken": "fake", "domain": "http://fakejira:8080"}},
        {"id": "testSmtp", "name": "Test SMTP", "type": "smtp",
         "data": {"host": "mailpit", "port": 1025, "secure": False, "disableStartTls": True,
                  "user": "", "password": ""}},
    ]
    WORK.mkdir(exist_ok=True)
    (WORK / "workflow.json").write_text(json.dumps([workflow]), encoding="utf-8")
    (WORK / "credentials.json").write_text(json.dumps(credentials), encoding="utf-8")


def start():
    compose("down", "-v", check=False)
    compose("up", "-d")
    wait_for(f"{N8N}/healthz/readiness")
    compose("exec", "-T", "n8n", "n8n", "import:credentials", "--input=/work/credentials.json")
    compose("exec", "-T", "n8n", "n8n", "import:workflow", "--input=/work/workflow.json")
    compose("exec", "-T", "n8n", "n8n", "publish:workflow", f"--id={WORKFLOW_ID}")
    compose("restart", "n8n")
    wait_for(f"{N8N}/healthz/readiness")
    time.sleep(3)


def sent_email():
    messages = json.loads(http(f"{MAIL}/api/v1/messages")[1])["messages"]
    if not messages:
        return None
    return json.loads(http(f"{MAIL}/api/v1/message/{messages[0]['ID']}")[1])["HTML"]


def sections(html):
    if html is None:
        return [], []
    tested, rest = html.split("Bugs I Opened", 1)
    opened = rest.split("Copy for Timesheet", 1)[0]
    keys = lambda part: sorted(re.findall(r"<b>(DEMO-\d+)</b>", part))
    return keys(tested), keys(opened)


def report(date):
    http(f"{MAIL}/api/v1/messages", "DELETE")
    started = time.perf_counter()
    status, body = http(f"{N8N}/webhook/jira-report?date={date}")
    seconds = time.perf_counter() - started
    time.sleep(0.5)
    return status, body, seconds, sent_email()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("workflow", nargs="?", default=str(TESTS.parent / "JIRA Daily Summary.json"))
    parser.add_argument("--keep", action="store_true", help="leave the test containers running")
    args = parser.parse_args()

    prepare(Path(args.workflow))
    start()
    passed, total = 0, 0

    for name, tickets, tested, opened in SCENARIOS:
        http(f"{JIRA}/__load", "POST", tickets)
        status, body, seconds, html = report(DAY)
        got = sections(html)
        want = (sorted(tested), sorted(opened))
        ok = got == want and (html is not None) == bool(tested or opened)
        total += 1
        passed += ok
        print(f"{'PASS' if ok else 'FAIL'}  {name}  ({seconds:.2f}s)")
        if not ok:
            print(f"      expected tested={len(want[0])} opened={len(want[1])}, "
                  f"got tested={len(got[0])} opened={len(got[1])}, HTTP {status}")

    status, _, _, html = report("2026-02-30")
    ok = status >= 400 and html is None
    total += 1
    passed += ok
    print(f"{'PASS' if ok else 'FAIL'}  An impossible date is rejected")

    print(f"\n{passed}/{total} scenarios passed")
    if not args.keep:
        compose("down", "-v")
    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
