# Jira Daily Summary (n8n)

An n8n workflow that emails you what you did in Jira on your last working day: the tickets you tested and the bugs you opened, with links ready to paste into a timesheet.

**Tested end to end: 14 of 14 scenarios pass** in a real n8n instance against a simulated Jira ([details](VERIFICATION.md)).

![Example report built from made-up tickets](docs/demo-email.png)

*Example report. All tickets are made up.*

## How it works

![The workflow in n8n](docs/workflow.png)

1. **Trigger:** runs Saturday to Wednesday at 8:46 AM (Thursday and Friday are the weekend), or on demand through a webhook.
2. **Search:** three Jira searches find tickets assigned to you, reported by you, and everything else updated since the report date.
3. **Check:** each ticket's comments and history are read, and only *your* actions on that date count.
4. **Send:** the report goes out through Gmail. No activity means no email.

| Situation on the report date | Tested | Bugs opened |
|---|:---:|:---:|
| You commented or changed the status, on any ticket | Yes | |
| You opened it and did nothing else | | Yes |
| You opened it and also commented or changed the status | Yes | Yes |
| Only other people acted on it | | |
| Its status is now `Ready for QA` or `Canceled` | | |

## Setup

You need Docker Desktop, a Jira Cloud account and a Gmail account.

### 1. Start n8n

```powershell
Copy-Item .env.example .env
# Edit .env and set N8N_ENCRYPTION_KEY to a new long random secret.
docker compose up -d
```

Open http://localhost:5678 and create the owner account. The port is bound to `127.0.0.1`, so only your computer can reach it.

### 2. Create the credentials in n8n

- **Jira SW Cloud API:** your site address (`https://your-domain.atlassian.net`), your Atlassian email, and an [API token](https://id.atlassian.com/manage-profile/security/api-tokens).
- **Gmail OAuth2:** in [Google Cloud Console](https://console.cloud.google.com), enable the Gmail API, create a *Web application* OAuth client with the redirect URI `http://localhost:5678/rest/oauth2-credential/callback`, add yourself as a test user, then paste the client ID and secret into n8n and connect.

### 3. Import and configure

Import `JIRA Daily Summary.json`, then:

1. In **Calculate Report Date**, set the two lines at the top:
   ```javascript
   const jiraBaseUrl = 'https://YOUR-DOMAIN.atlassian.net';
   const myAccountId = 'YOUR_ACCOUNT_ID';
   ```
   Your account ID is the last part of your Jira profile URL (`.../jira/people/<account id>`).
2. Select your Jira credential in the three **Fetch ... Tickets** nodes and in **Fetch Changelog**.
3. In **Send Daily Summary**, select your Gmail credential and set the recipient.
4. Activate the workflow.

Different weekend? Change the days in **Daily Trigger** and the `daysBack` line in **Calculate Report Date**.

## Run it manually

```
http://localhost:5678/webhook/jira-report
http://localhost:5678/webhook/jira-report?date=2026-07-21
```

Without `date` it reports the previous working day. Impossible dates such as `2026-02-30` are rejected.

## Tests

```powershell
python tests/run_tests.py
```

Needs only Docker and Python. It starts a throwaway n8n, a fake Jira with made-up tickets and a local mail catcher, runs the workflow for each scenario, and checks the email that comes out.

## Backup

```powershell
.\backup-n8n.ps1
```

Saves the n8n data to `backups/` (not committed). Keep the `.env` key with it, because the saved credentials are encrypted with that key.

## Limits

- Tested against a simulated Jira, not a live site.
- Jira returns only part of a very long ticket history in one response, so on tickets with a great many changes or comments an action could be missed.
- Status exclusions use the ticket's current status, not its status on the report date.
- Docker must be running at the scheduled time.

## Author

Odai Ayyad · [LinkedIn](https://linkedin.com/in/odai-ayyad) · [GitHub](https://github.com/OdaiAyyad)

MIT License.
