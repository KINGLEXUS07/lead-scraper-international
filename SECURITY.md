# Security

Do not commit:

- `.env`
- browser profiles
- cookies
- SQLite databases
- CSV exports with leads
- API keys or webhook secrets

Before publishing a fork, run:

```powershell
git status --short
git check-ignore -v .env data\leads.sqlite data\exports\maps_businesses.csv
```

Outbound messaging is intentionally outside this scraper. Review every lead before contacting it.
