# Picstract

Picstract turns full research articles into short, scientifically grounded visual stories.
Every Picstract is a three-panel cartoon that answers:

1. **Why?** The research question and motivation
2. **How?** The methodology and experiments
3. **What?** The results and implications

Picstract is a doorway into the original research, not a replacement for it.

## Architecture

| Component    | Technology                              |
| ------------ | --------------------------------------- |
| Frontend     | React + Vite + Material UI              |
| Animation    | SVG + GSAP                              |
| Backend      | Django REST Framework                   |
| Database     | PostgreSQL                              |
| Job queue    | Celery + Redis                          |
| PDF parsing  | GROBID                                  |
| AI inference | Cloud APIs (Claude, image generation)   |
| Storage      | S3-compatible object storage            |

### Processing pipeline

1. Upload gate: size limit, captcha, rate limits, daily spend cap
2. File validation: genuine, readable, unencrypted PDF
3. Deduplication by SHA-256 of the file
4. GROBID: metadata, DOI, sectioned full text
5. Deduplication by DOI / arXiv ID / title + first author
6. Structural validation
7. Cheap AI classification: is this a research article fit for visualization?
8. Full analysis of the entire paper into structured Why / How / What JSON
9. Verification: every quote and number must appear in the source text
10. Illustration of three text-free panels
11. Publish under a permanent slug; the original PDF is discarded

Numbers and captions are rendered as HTML/SVG from verified data, never baked into images.

## Repository layout

```
backend/    Django + DRF + Celery
frontend/   React + Vite + MUI + GSAP
docker-compose.yml   Local services: PostgreSQL, Redis, GROBID
```

## Local development

```bash
cp .env.example .env
docker compose up -d          # postgres, redis, grobid

# backend
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver

# celery worker (separate shell)
celery -A config worker -l info

# frontend (separate shell)
cd frontend
npm install
npm run dev
```

## License

MIT
