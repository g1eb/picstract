# Picstract

[![A Picstract comic strip: three hand-drawn panels, Why?, How? and What?, telling the story of a research paper](frontend/public/social-preview.png)](https://picstract.com/)

**Research, in three pictures.** Drop in a research paper and Picstract reads the whole thing, then
tells its story as a three-panel cartoon:

1. **Why?** The question, and why it mattered
2. **How?** What the authors actually did
3. **What?** What they found, and how sure they are

Below the cartoon, each panel is explained in plain words, backed by sentences quoted straight
from the paper, with the key numbers, the paper's limitations and a ready-to-copy citation.

Picstract is a doorway into the original research, not a replacement for it. Every page links
back to the paper itself and to Google Scholar.

## See it

From upload to cartoon in about five minutes:

| 1. Upload a paper | 2. Watch it being made |
| --- | --- |
| [![The Picstract home page with an upload box](docs/screenshots/home.png)](docs/screenshots/home.png) | [![The progress screen: four steps, with the panels being drawn](docs/screenshots/progress.png)](docs/screenshots/progress.png) |
| **3. Read the story** | **4. Browse the gallery** |
| [![A paper page: the title, links to the original and Google Scholar, and the three-panel comic strip](docs/screenshots/paper.png)](docs/screenshots/paper.png) | [![The gallery: six papers, each shown as a strip of three cartoon panels](docs/screenshots/gallery.png)](docs/screenshots/gallery.png) |

The drawings are hand-made-looking SVG scenes with a recurring cast of characters, and they move:
characters bob and blink, gears spin, stars twinkle. Every word and number on the page is real
text, never part of a picture, and every quote and number has been checked against the paper.

## Privacy

Picstract keeps the cartoons and nothing about the people who make them.

- **No accounts, no tracking cookies, no analytics scripts.** Picstract sets no cookies, and its
  fonts and scripts come from Picstract itself; the one outside script is Cloudflare's upload
  check (below). Our visitor numbers come from the web server's own access logs, the record of
  requests every web server keeps, and those logs never leave our server.
- **Your PDF is deleted** as soon as it has been read, and its file name with it. What stays is
  the published Picstract: the paper's public details (title, authors, DOI), the story and the
  drawings, plus a fingerprint of the file so the same paper isn't processed twice.
- **No IP addresses in our database.** A one-way hash of yours enforces the daily upload limit and
  is erased after 24 hours.
- **Who else sees the paper:** its text is sent to Anthropic's Claude API, which writes and draws
  the story. The upload check is Cloudflare Turnstile, which sees your IP address to tell people
  from bots.

## How it works

1. **Upload gate:** Cloudflare Turnstile, size and page limits, a daily limit per uploader and a
   monthly spending cap
2. **File checks:** a genuine, unencrypted PDF with real text (scans and "Print to PDF" page images
   are turned away with a hint to fetch the publisher's PDF)
3. **Deduplication** by file fingerprint, then by DOI, arXiv ID or title and first author: a paper
   that is already published opens straight away, for free
4. **GROBID** turns the PDF into structured text: title, authors, sections and references
5. **Screening:** Claude Haiku checks that this is a research article worth illustrating
6. **Analysis:** Claude Opus reads the whole paper and writes the Why / How / What story, the key
   numbers and the limitations
7. **Verification:** every quote and number must appear in the paper's text, or it is dropped
8. **Drawing:** Claude Opus draws the three panels together as animated SVG, in a warm house style
   with one shared cast; each drawing is cleaned down to plain shapes before it is stored
9. **Publish** under a permanent link; the PDF is already gone

A new paper takes about six minutes and costs roughly $0.70 to $1.00 in API fees.

## Architecture

| Component    | Technology                                       |
| ------------ | ------------------------------------------------ |
| Frontend     | React, Vite, Material UI                         |
| Animation    | Inline SVG and GSAP                              |
| Backend      | Django REST Framework                            |
| Database     | PostgreSQL                                       |
| Job queue    | Celery and Redis                                 |
| PDF parsing  | GROBID                                           |
| AI           | Claude Haiku 5.5 (screening), Claude Opus 5.5 (analysis and drawing) |
| Bot check    | Cloudflare Turnstile                             |

```
backend/             Django, DRF and Celery: the pipeline in backend/papers/
frontend/            React, Vite, MUI and GSAP
docs/screenshots/    The images in this README
docker-compose.yml   Local services: PostgreSQL, Redis and GROBID
```

## Local development

You need Docker, Python 3.12 and Node.js 20.19 or newer, plus an Anthropic API key.

```bash
cp .env.example .env              # then set ANTHROPIC_API_KEY
docker compose up -d --wait       # PostgreSQL, Redis and GROBID (GROBID needs about 4.5 GB of RAM)

# backend
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver

# Celery worker (another terminal, in backend/)
celery -A config worker -l info --pool solo

# frontend (another terminal)
cd frontend
npm install
npm run dev                       # http://localhost:5173
```

Leave the Turnstile keys empty in development: the site then uses Cloudflare's always-pass test
keys. Real keys go in `TURNSTILE_SECRET_KEY` (root `.env`) and `VITE_TURNSTILE_SITE_KEY`
(`frontend/.env`). The secret key must never go in the frontend.

Run the backend tests with `python manage.py test papers`, and check the frontend with
`npm run lint` and `npm run build`.

### Maintenance commands

| Command | What it does |
| --- | --- |
| `python manage.py forget_uploaders` | Erases upload fingerprints older than a day. Run it daily. |
| `python manage.py redraw_panels --all` | Draws every published paper's panels again, e.g. after a style change. Takes slugs too. |

## License

[MIT](LICENSE)
