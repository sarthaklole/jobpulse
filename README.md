# JobPulse

Job discovery and market intelligence for India (MVP). Django REST API + React.

## Run it
Needs Python 3.10+ and Node 18+.

Terminal 1 (backend):

    cd backend
    python -m venv .venv
    source .venv/bin/activate        # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    python manage.py migrate
    python manage.py import_jobs ../data/sample_jobs.csv
    python manage.py runserver

Terminal 2 (frontend):

    cd frontend
    npm install
    npm run dev

Open http://localhost:5173. Optional admin: `python manage.py createsuperuser`, then http://localhost:8000/admin.

## Live data and hosting
See DEPLOY.md. Tests: `cd backend && python manage.py test`.

## Data source
`data/sample_jobs.csv` is **synthetic** (120 fictional listings from `data/make_sample.py`). It has no source links, because none exist.
To use real data, prepare a CSV with the same columns plus a `.meta.json` with the same keys, after checking its licence.
`skills` is separated by `;`, `salary_period` is `annual` or `monthly`, `currency` must be `INR` to be compared, dates are `YYYY-MM-DD`.

## Limitations
Sample data says nothing about the real market. No live vacancy checks, logins or applications. Renaming a row that has no `source_id` creates a new record. Rows removed from a CSV stay in the database.

## Screenshots
Add your own to `docs/screenshots/` after running: dashboard, job explorer, HR insights.
