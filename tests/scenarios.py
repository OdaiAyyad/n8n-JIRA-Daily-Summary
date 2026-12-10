"""Test scenarios. Each one has made-up tickets and the correct report for them."""
from fake_jira import ME

DEV = "000000:developer"
DAY = "2026-07-21"  # the day being reported
BEFORE = "2026-07-20"
AFTER = "2026-07-22"


def at(day, hour=10):
    return f"{day}T{hour:02d}:00:00.000+0300"


def ticket(n, *, assignee=ME, reporter=DEV, status="Ready for Production", created=BEFORE,
           comments=(), status_changes=()):
    """comments and status_changes are lists of (author, day)."""
    comments = [(a, at(d)) for a, d in comments]
    status_changes = [(a, at(d, 11)) for a, d in status_changes]
    events = [at(created, 9)] + [t for _, t in comments + status_changes]
    return {
        "key": f"DEMO-{n}",
        "type": "Bug",
        "summary": f"Sample ticket {n}",
        "status": status,
        "assignee": assignee,
        "reporter": reporter,
        "created": at(created, 9),
        "updated": max(events),
        "comments": comments,
        "status_changes": status_changes,
    }


MANY = [ticket(n, assignee=DEV, reporter=ME, status="To Do", created=DAY) for n in range(100, 160)]

# (name, tickets, expected "tested" keys, expected "opened" keys)
SCENARIOS = [
    ("Comment on my ticket counts as tested",
     [ticket(1, comments=[(ME, DAY)])], ["DEMO-1"], []),
    ("Status change on my ticket counts as tested",
     [ticket(2, status_changes=[(ME, DAY)])], ["DEMO-2"], []),
    ("Bug I opened, with no action yet",
     [ticket(3, assignee=DEV, reporter=ME, status="To Do", created=DAY)], [], ["DEMO-3"]),
    ("Bug I opened and also tested appears in both",
     [ticket(4, reporter=ME, created=DAY, comments=[(ME, DAY)])], ["DEMO-4"], ["DEMO-4"]),
    ("Developer's action is not counted as mine",
     [ticket(5, comments=[(DEV, DAY)], status_changes=[(DEV, DAY)]),
      ticket(50, comments=[(ME, DAY)])], ["DEMO-50"], []),
    ("My action on an earlier day is not counted",
     [ticket(6, comments=[(ME, BEFORE), (DEV, DAY)]),
      ticket(60, comments=[(ME, DAY)])], ["DEMO-60"], []),
    ("Ready for QA and canceled tickets are hidden",
     [ticket(7, status="Ready for QA", comments=[(ME, DAY)]),
      ticket(8, reporter=ME, status="Canceled", created=DAY),
      ticket(70, comments=[(ME, DAY)])], ["DEMO-70"], []),
    ("Comment on someone else's ticket counts",
     [ticket(9, assignee=DEV, comments=[(ME, DAY)])], ["DEMO-9"], []),
    ("Status change on someone else's ticket counts",
     [ticket(10, assignee=DEV, status_changes=[(ME, DAY)])], ["DEMO-10"], []),
    ("Comment on an unassigned ticket counts",
     [ticket(11, assignee=None, comments=[(ME, DAY)])], ["DEMO-11"], []),
    ("Ticket updated again the next day is still reported",
     [ticket(12, comments=[(ME, DAY), (DEV, AFTER)])], ["DEMO-12"], []),
    ("All 60 bugs opened in one day are listed",
     MANY, [], [t["key"] for t in MANY]),
    ("No activity sends no email",
     [ticket(13, comments=[(DEV, DAY)])], [], []),
]
