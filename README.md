# Asset Movement Console

This project is a separate Django web app for barcode-based asset movement between Snipe-IT and Koha.

## What it does
- scans asset barcodes
- looks up asset details from Snipe-IT
- looks up student or patron details from Koha
- shows asset photos from Snipe-IT when available
- shows student photos from Koha when database access is configured
- stores only movement history in the local database
- supports dashboard and date-based reports
- supports login roles for operators and admins
- includes an in-app user management module for admins

## Run locally
1. Install dependencies: `py -m pip install -r requirements.txt`
2. Copy `.env.example` to `.env` and fill in your real local values
3. Run migrations: `py manage.py makemigrations asset_movement && py manage.py migrate`
4. Start the server: `py manage.py runserver`

## Notes
- The local database stays lean.
- Profiles and master records are pulled from Koha and Snipe-IT when needed.
- Asset photos come from the Snipe-IT `image` field or model image path.
- Student photos are fetched from Koha's `patronimage` table as a blob and streamed through Django, so the browser does not need to log into Koha directly.
- Snipe-IT sync is disabled by default until a safe user mapping is defined.
- Use Django's built-in admin site to create users and assign them to the `Admin` or `Operator` group.
- Or use the in-app `Users` page for listing, creating, and updating accounts.
- Do not commit real Koha, Snipe-IT, or database credentials. Keep them in local environment variables only.
- The app automatically loads settings from a local `.env` file in the project root.
