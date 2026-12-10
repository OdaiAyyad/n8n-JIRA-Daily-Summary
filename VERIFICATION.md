# Verification log

## 10 December 2026

**Setup:** Intel Core i5-10300H, 24 GB RAM, Windows 11, Docker 29.10.1, n8n 3.5.6.
**Command:** `python tests/run_tests.py`

The real workflow runs inside n8n. Jira is replaced by `tests/fake_jira.py` and Gmail by an SMTP node that sends to a local mail catcher. Each scenario passes only if the email lists exactly the expected tickets in each section.

### Results

| Scenario | Before fixes | After fixes |
|---|:---:|:---:|
| Comment on my ticket counts as tested | Pass | Pass |
| Status change on my ticket counts as tested | Pass | Pass |
| Bug I opened, with no action yet | Pass | Pass |
| Bug I opened and also tested appears in both | Pass | Pass |
| Developer's action is not counted as mine | Pass | Pass |
| My action on an earlier day is not counted | Pass | Pass |
| Ready for QA and canceled tickets are hidden | Pass | Pass |
| Comment on someone else's ticket counts | Pass | Pass |
| Status change on someone else's ticket counts | **Fail** | Pass |
| Comment on an unassigned ticket counts | **Fail** | Pass |
| Ticket updated again the next day is still reported | **Fail** | Pass |
| All 60 bugs opened in one day are listed | **Fail** (50 of 60) | Pass |
| No activity sends no email | Pass | Pass |
| An impossible date is rejected | Pass | Pass |
| **Total** | **10 / 14** | **14 / 14** |

### Run time (webhook call to finished email, 10 runs each)

| Tickets in report | Median | Range |
|---|---|---|
| 10 | 0.18 s | 0.17 to 0.21 s |
| 60 | 0.51 s | 0.46 to 0.61 s |

The fake Jira runs on the same machine, so these times exclude real Jira and Gmail network delay.

### Fixes

1. Searches required the ticket's *last* update to fall on the report date. The upper date limit is removed; the code already checks the date of each action.
2. The "reported" search returned at most 50 tickets. It now returns all.
3. Status changes on other people's tickets were ignored. The third search now includes ticket history.
4. The third search skipped unassigned tickets. The assignee and reporter filters are removed.
5. The backup script pointed at a volume that Compose did not create. The Compose project name is now fixed. Checked by running a backup and confirming it contains `database.sqlite`.
6. Personal and company values were replaced with placeholders, set in one place.

### Not covered

- A live Jira Cloud site and real Gmail delivery.
- The scheduled trigger and the "Saturday reports Wednesday" rule (the tests pass a date explicitly).
- Very long ticket histories that Jira would split across pages.
