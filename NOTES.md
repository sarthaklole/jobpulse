# JobPulse study notes (from zero)

## 1. The project in 30 seconds
JobPulse lets people search job listings and see patterns in them (skills, salaries, cities). Job seekers find jobs; HR people study the market. It does not accept applications.

## 2. Basic web ideas
- **Frontend**: what runs in the browser (what you see). **Backend**: a program on a server that holds data and rules.
- **HTTP**: how they talk. The browser sends a request (`GET /api/jobs/`), the server sends a response with a status code (200 OK, 400 bad input, 404 not found).
- **API**: the list of requests a backend accepts. **REST** style: each URL names a thing, the HTTP method says the action. Ours only reads (GET).
- **JSON**: text format for data, e.g. `{"city": "Pune", "count": 12}`.
- **CORS**: browsers block a page on one address (port 5173) from reading another (port 8000) unless that server allows it. We allow only our frontend. CORS is a browser rule, not authentication.

## 3. Technologies
**Python**: the backend language. **pip** installs its packages; a **virtual environment** (`.venv`) keeps them separate per project.

**Django**: Python web framework. You get:
- *Models*: a Python class per database table.
- *ORM*: write `Job.objects.filter(title__icontains="data")` and Django writes the SQL. `__` follows relations or picks an operation.
- *Migrations*: files that record table changes; `migrate` applies them.
- *URLs* map addresses to *views* (functions or classes that answer requests).
- *Admin*: free data-editing website. *Management command*: your own `manage.py` command (ours: `import_jobs`).

**Django REST Framework (DRF)**: builds JSON APIs on Django. A *serializer* turns a model object into JSON. `ListAPIView` and `RetrieveAPIView` give list and detail endpoints. *Pagination* sends 10 jobs at a time.

**SQLite**: a database stored in one file, no server. Good for an MVP, weak with many simultaneous writers; PostgreSQL is the next step.

**Database ideas**: a *primary key* identifies a row; a *foreign key* points to another row (job → company). *Many-to-many* (jobs ↔ skills) needs a middle table, `JobSkill`. A *unique constraint* makes the database refuse duplicates.

**Pandas**: Python data library. We use it to read the CSV into a table (*DataFrame*). Cleaning is plain Python, row by row.

**JavaScript**: the browser's language. `fetch` requests data and returns a *promise* (a result that arrives later), handled with `.then` and `.catch`.

**React**: builds the screen from *components* (functions returning JSX, which looks like HTML).
- *Props*: inputs passed into a component.
- *State* (`useState`): data that, when changed, redraws the screen.
- *Effect* (`useEffect`): runs after drawing, e.g. to fetch data.
- *Custom hook*: our `useApi` reuses fetch, loading and error logic.

**Vite**: runs the frontend during development and builds it for release. **npm** installs JavaScript packages listed in `package.json`. **Recharts**: chart components. **CSS**: styling; flexbox, grid and media queries make it fit phones. **Git/GitHub**: version history and hosting; `.gitignore` lists files not to commit. (The repository is not created yet: run `git init`.)

## 4. How a request flows
CSV → `import_jobs` → SQLite. Then: you pick "Pune" → React state changes → `useApi` calls `/api/analytics/skills/?city=Pune` → Django URL → view → `filter_jobs` validates and filters → ORM queries SQLite → JSON → React draws the chart.

## 5. File map
| File | Job |
|---|---|
| backend/manage.py | runs Django commands |
| config/settings.py, urls.py | configuration; address list |
| jobs/models.py | tables: Company, Location, Skill, Job, JobSkill, Dataset |
| jobs/migrations/ | table creation steps |
| jobs/management/commands/import_jobs.py | validate, clean, deduplicate, save |
| jobs/filters.py | checks query parameters, filters jobs |
| jobs/serializers.py | job → JSON |
| jobs/views.py | job and analytics endpoints |
| jobs/admin.py, apps.py | admin screens; app registration |
| data/ | sample generator, CSV, provenance |
| frontend/src/App.jsx | layout, navigation, shared filters, footer |
| Jobs.jsx, Analytics.jsx | job explorer; dashboard and analysis pages |
| api.js, components.jsx, styles.css | fetching; chart and loading states; looks |
| index.html, main.jsx, vite.config.js, package.json | frontend startup and setup |

(`__init__.py` files just mark Python folders.)

## 6. Decisions you should be able to defend
- **Duplicates**: a SHA-256 *hash* (fixed-length fingerprint) of source + source ID, else of title, company, date, description and city. A second hash of the row detects changes: unchanged rows are skipped.
- **Bad rows**: each row is its own *transaction* (all or nothing), so one failure does not stop the import.
- **Missing salary**: stored as NULL, never 0, or averages would drop.
- **Monthly pay** is multiplied by 12. Unknown period or non-INR is not compared (raw values stay in `original`).
- **Median** rather than average: a few very high salaries distort it less. We take each range's midpoint first. Under 5 records we show "insufficient"; 5 is a chosen threshold, not a statistical guarantee.
- **Skills**: a dictionary maps "nodejs" → "Node.js"; each job counts once per skill.
- **Insights** are fixed rules over query results, not AI.
- **Security**: input validation, ORM (prevents SQL injection), safe external links, secret key from an environment variable.

## 7. Interview questions
- **How is it different from Naukri or LinkedIn?** They offer far more, including employer insights. This is a small project focused on transparent analysis with visible sample sizes and sources.
- **Where is the data from?** Currently synthetic sample data. Say this plainly; the importer is ready for a licensed CSV.
- **Why Django? Why React?** Django gives ORM, migrations and admin quickly; React makes filter-driven screens easy to update.
- **What would you improve?** Automated tests, PostgreSQL, permitted API ingestion, CSV export, login.
- **What is weak now?** No tests; the summary and filters run fresh queries on every keystroke in the dashboard; role matching is title text; grouping by role uses exact titles.
- **What did you build yourself?** Be honest about AI help, and run and change the code until you can explain it.

## 8. Practice
Run it, import twice (second run should say skipped: 120), break one CSV row and read the rejection, then add one new filter.

## 9. Version 2: live data and hosting
- **MCP (Model Context Protocol)**: a standard way for programs to call "tools" on a server using JSON-RPC messages. It is not a plain REST API: you open a session, then call `search_jobs` and `get_job`. Here our Django code is the MCP client. No AI model is involved.
- **Flow**: schedule → `collect_jobs` → client → normaliser → importer → PostgreSQL → API → React.
- **async/await**: Python's way to wait for network replies; `asyncio.run` starts it from ordinary code.
- **Reliability**: timeouts, limited retries, a pause between calls, and a unique "running" row that stops two runs overlapping. A failed run deletes nothing.
- **PostgreSQL**: a database server; used in production because hosted disks may be wiped on redeploy.
- **Environment variables**: settings and secrets kept outside the code.
- **Gunicorn** runs Django in production; **WhiteNoise** serves the admin's CSS; **GitHub Actions** runs our schedule.
- **Tests** use a *mock* (a fake provider reply), so they need no network.
