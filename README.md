# GitHub Friendship Finder — City-based contact list

A local Streamlit application for finding GitHub users in one selected US city, keeping only profiles that expose a public email address, maintaining a structured contact list, preparing individual message drafts, and tracking contact status.

## Search interface

- Choose one state from the 50 states in the supplied `us_states_and_cities.xlsx` list.
- Choose exactly one city from that state's radio-button options.
- Programming-language selection has been removed.
- Optional interest keywords remain available.
- The app searches the selected city and state as a single GitHub user-search query.
- The search result cap is configurable; GitHub limits each individual user search to 1,000 results. The default is 25 because deeper profile investigation makes several API calls per candidate.

## Contact-list schema

The developer list and CSV export use exactly these columns, in this order:

1. username
2. name
3. Location
4. Email (required)
5. Contact Status
6. Github profile
7. Bio
8. public phone number
9. Personal Website / Blog URL
10. Linkedin profile url
11. other social profile url
12. discord or telegram id

Only developers with a public email are saved. Email can come from the GitHub profile API or the developer's own profile README. The app checks the GitHub profile API fields (`blog` and `twitter_username`), the developer's profile README, and up to two recently updated public repository READMEs. The profile README can prefill contact fields. Links found in repository READMEs are shown as review-only findings because they may belong to a project, collaborator, or another person. Phone numbers are extracted only when explicitly labeled (for example, `Phone:` or `Tel:`). Missing fields remain blank. The app does not guess contact details or crawl external websites.

## Pagination and outreach

- Search results show 10 developers per page with Previous and Next controls.
- Saved developers in the draft section are also paginated 10 per page.
- Contact status is stored locally in SQLite.
- The app does not send email. It creates a draft for manual review and sending.
- Mark a developer as Contacted only after you have actually sent the message.

## GitHub API limitations

GitHub Search is not a complete census of every developer in a city. Location is user-entered profile text and matching can be incomplete. Search results have a 1,000-result ceiling per query. Checking each candidate's public email requires a separate API request, so large searches can reach API rate limits. If a limit is reached, wait for GitHub's reset time; do not retry repeatedly.

## Windows setup

Python 3.11 is recommended.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
```

Add your token to `.env`:

```text
GITHUB_TOKEN=your_github_personal_access_token
```

Run the app:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Run tests:

```powershell
.\.venv\Scripts\python.exe -m unittest
```

Keep `.env` private. Never share your GitHub token.
