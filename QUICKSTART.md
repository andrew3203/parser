# Quick Start Guide

## 1. Setup Environment

```bash
# Copy environment template
cp .env.example .env

# Edit .env and add your FinanceMarker credentials
nano .env
```

Required fields in `.env`:
```bash
FINANCEMARKER_LOGIN=your_email@example.com
FINANCEMARKER_PASSWORD=your_password
```

## 2. Install Playwright Browser

```bash
playwright install chromium
```

## 3. Test Parser

```bash
# Run parser directly
python parser.py
```

Expected output:
```
INFO - Parsing completed successfully!
INFO - Token: Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...
INFO - Cookies count: 5 cookies
```

## 4. Start FastAPI Server

```bash
# Local development
uvicorn main:app --reload

# Or with Docker
docker-compose up --build
```

## 5. Test API

```bash
# Health check
curl http://localhost:8000/health

# Get authentication data
curl http://localhost:8000/auth

# Manual refresh
curl -X POST http://localhost:8000/refresh
```

## Debugging

If something goes wrong, enable visual mode:

```bash
# In .env
PLAYWRIGHT_HEADLESS=false
```

Then run `python parser.py` and watch the browser.

## Next Steps

- Read [TESTING.md](TESTING.md) for comprehensive testing guide
- Read [README.md](README.md) for detailed documentation
- Check logs if parsing fails
- Verify `db.json` was created with valid data

## Common Issues

**Login fails?**
- Verify credentials in `.env`
- Check if captcha appears (run with `PLAYWRIGHT_HEADLESS=false`)

**Timeout errors?**
- Increase timeout: `PLAYWRIGHT_TIMEOUT=60000` in `.env`

**Empty db.json?**
- Re-run parser: `python parser.py`
- Check logs for errors

---

For detailed testing and troubleshooting, see [TESTING.md](TESTING.md).
