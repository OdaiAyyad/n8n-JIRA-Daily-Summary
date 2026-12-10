"""A small stand-in for the parts of Jira Cloud that the workflow calls.

Serves made-up tickets, so the workflow can be tested without a real Jira account.
"""
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

ME = "000000:test-user"
ISSUES = {}


def matches(issue, jql):
    """Evaluate the JQL subset used by the workflow, with Jira's rules for empty fields."""

    def user_clause(m):
        field, op = m.group(1), m.group(2)
        value = issue[field]
        if op == "=":
            return str(value == ME)
        # In Jira, "!=" does not match tickets where the field is empty.
        return str(value is not None and value != ME)

    expr = re.sub(r"(assignee|reporter)\s*(!=|=)\s*currentUser\(\)", user_clause, jql)
    expr = re.sub(r"(assignee|reporter) is EMPTY", lambda m: str(issue[m.group(1)] is None), expr)
    expr = re.sub(
        r'updated\s*(>=|<)\s*"(\d{4}-\d{2}-\d{2})"',
        lambda m: str(
            issue["updated"][:10] >= m.group(2) if m.group(1) == ">=" else issue["updated"][:10] < m.group(2)
        ),
        expr,
    )
    expr = re.sub(
        r"issueType in \(([^)]*)\)",
        lambda m: str(issue["type"] in [t.strip() for t in m.group(1).split(",")]),
        expr,
    )
    expr = expr.replace("AND", "and").replace("OR", "or")
    if re.sub(r"True|False|and|or|[()\s]", "", expr):
        raise ValueError(f"Unsupported JQL: {jql}")
    return eval(expr)


def render(issue, with_changelog):
    def user(account_id):
        return None if account_id is None else {"accountId": account_id}

    out = {
        "id": issue["key"],
        "key": issue["key"],
        "fields": {
            "summary": issue["summary"],
            "status": {"name": issue["status"]},
            "assignee": user(issue["assignee"]),
            "reporter": user(issue["reporter"]),
            "created": issue["created"],
            "comment": {"comments": [{"author": user(a), "created": t} for a, t in issue["comments"]]},
        },
    }
    if with_changelog:
        out["changelog"] = {
            "histories": [
                {"author": user(a), "created": t, "items": [{"field": "status"}]}
                for a, t in issue["status_changes"]
            ]
        }
    return out


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def body(self):
        return json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")

    def do_POST(self):
        if self.path == "/__load":
            ISSUES.clear()
            ISSUES.update({i["key"]: i for i in self.body()})
            return self.reply(200, {"loaded": len(ISSUES)})
        if urlparse(self.path).path == "/rest/api/2/search/jql":
            request = self.body()
            try:
                found = [i for i in ISSUES.values() if matches(i, request["jql"])]
            except ValueError as error:
                return self.reply(400, {"errorMessages": [str(error)]})
            size = min(int(request.get("maxResults") or 50), 100)
            start = int(request.get("nextPageToken") or 0)
            with_changelog = "changelog" in str(request.get("expand", ""))
            response = {"issues": [render(i, with_changelog) for i in found[start : start + size]]}
            if start + size < len(found):
                response["nextPageToken"] = str(start + size)
            return self.reply(200, response)
        self.reply(404, {"errorMessages": ["Not found"]})

    def do_GET(self):
        url = urlparse(self.path)
        match = re.fullmatch(r"/rest/api/2/issue/([A-Z0-9-]+)", url.path)
        if match and match.group(1) in ISSUES:
            expand = parse_qs(url.query).get("expand", [""])[0]
            return self.reply(200, render(ISSUES[match.group(1)], "changelog" in expand))
        self.reply(404, {"errorMessages": ["Not found"]})


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
