# Gather

A Django site for running events. Guests get a ticket with a QR code, and organizers check them in at the door with a phone.

![List of upcoming events](docs/list.webp)

## What it does

- **Tickets:** one per person, with a QR code that works once.
- **Limited places:** when an event is full, people join a waiting list. A freed place goes to whoever has waited longest, and they get an email.
- **Check-in:** the organizer scans the code with a phone camera, or finds the guest by name.
- **Reminders:** a command emails guests the day before.
- **Roles:** organizers manage their own events. Admins manage every event and all people.

![A ticket with its QR code](docs/ticket.webp)

## How it fits together

```mermaid
flowchart TD
    G[Guest] --> J{Places left?}
    J -->|yes| T[Ticket with QR code]
    J -->|no| W[Waiting list]
    T -->|cancelled| F[Freed place]
    F --> W
    W -->|longest waiting first| T
    T --> M[Email]
    T --> R[Reminder the day before]
    T --> C[Organizer scans it at the door]
    C --> D[Checked in, once]
```

## Run it

Needs Python 3.12.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # then set SECRET_KEY
python manage.py migrate
python manage.py seed_demo --password choose-a-password
python manage.py runserver
```

Open http://127.0.0.1:8000 and log in as `demo_guest` or `demo_organizer`.

For a real site, run `python manage.py createsuperuser` instead of `seed_demo`, then add categories at `/admin/`. An event needs a category.

| Setting | Why |
|---|---|
| `SITE_URL` | Address used in emails and QR codes. A phone can only open the code if it can reach this address. |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | Gmail address and app password. Without them, emails are printed in the terminal and new accounts need no activation. |
| `DATABASE_URL` | SQLite is fine for trying it out. Use PostgreSQL for a real site, because SQLite cannot lock an event while a place is given out. |

Run `python manage.py send_reminders` every hour with cron or another scheduler. Nobody is reminded twice.

Uploaded photos are saved in `media/` and only served when `DEBUG` is on. A live site needs a web server or storage service for them.

## How places are given out

Everything that changes a place is in [`events/tickets.py`](events/tickets.py). It locks the event row first, so two people cannot both get the last place. A test starts five threads that race for one place and checks that exactly one wins.

Emails are sent only after the database change is saved, and a mail failure never loses a ticket.

## Tests

```bash
pip install -r requirements-dev.txt
python manage.py test
ruff check .
```

The race test needs PostgreSQL and is skipped on SQLite. After changing a template, run `npm install` once and then `npm run build:tailwind`.

## Licence

[MIT](LICENSE).
