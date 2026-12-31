# Hosting JobPulse

Check each service's current free-tier limits (sleeping, database size and expiry) before relying on it.

## 0. Check the data source first
Read Youth4work's terms (links on https://mcp.youth4work.com/) or ask them in writing whether you may **store, publicly display and refresh** their listings. Do not enable collection until the answer is yes. Then test locally, from `backend`:

    pip install -r requirements.txt
    python manage.py migrate
    python manage.py collect_jobs --dry-run

Compare the printed fields with `jobs/services/normalizers.py` (title, company, city, url, posted, salaryLakhsPerYear, experienceYears, skills). Then set `JOB_PROVIDER_ENABLED=True` (PowerShell: `$env:JOB_PROVIDER_ENABLED="True"`) and run `python manage.py collect_jobs`.

## 1. GitHub
    git init && git add . && git commit -m "JobPulse"
Create an empty repository on GitHub and push to it.

## 2. Database
Create a free PostgreSQL database (for example at neon.tech) and copy its connection URL.

## 3. Backend (Render)
New > Blueprint > pick the repository. Enter `DATABASE_URL`. For `CORS_ALLOWED_ORIGINS` enter a placeholder for now. Your API is at `https://<service>.onrender.com/api/jobs/`.

## 4. Frontend (Vercel)
Import the repository, set Root Directory to `frontend`, add `VITE_API_URL=https://<service>.onrender.com/api` (no trailing slash), deploy. Then set `CORS_ALLOWED_ORIGINS` on Render to the Vercel address, no trailing slash, and redeploy.

## 5. Schedule (GitHub Actions, every 12 hours)
In the repository: Settings > Secrets and variables > Actions. Add secret `DATABASE_URL` and variable `JOB_PROVIDER_ENABLED=True`. Run it once from the Actions tab. GitHub may delay scheduled runs, and can disable them in inactive repositories.

## Admin
From your computer, set `DATABASE_URL` to the production URL, run `python manage.py createsuperuser`, then open `/admin` on the Render address to see collection runs.

## Do not
Load the sample CSV or Adzuna data into the hosted database, or commit `.env` files.

## Check
Open the site on your phone over mobile data; follow an original-listing link.
