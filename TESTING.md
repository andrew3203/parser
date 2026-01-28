# Testing Guide for DeepBriefParser

## Prerequisites

Before testing the parser, ensure you have:

1. Valid FinanceMarker account credentials
2. Python 3.12+ installed
3. All dependencies installed
4. Playwright browsers installed

## Setup

### 1. Create `.env` file

Copy the example environment file and fill in your credentials:

```bash
cp .env.example .env
```

Edit `.env` and add your FinanceMarker credentials:

```bash
# FinanceMarker Credentials (REQUIRED)
FINANCEMARKER_LOGIN=your_real_email@example.com
FINANCEMARKER_PASSWORD=your_real_password
FINANCEMARKER_URL=https://financemarker.ru

# For debugging, you can disable headless mode
PLAYWRIGHT_HEADLESS=false

# Optional: Increase timeout if you have slow internet
PLAYWRIGHT_TIMEOUT=60000
```

### 2. Install Playwright browsers

```bash
playwright install chromium
```

## Running Tests

### Test 1: Direct Parser Execution

Run the parser directly to test the full flow:

```bash
python parser.py
```

**Expected output:**

```
INFO - Starting FinanceMarker parsing...
INFO - [STEP 1] Navigating to https://financemarker.ru
INFO - [STEP 2] Clicking login button...
INFO - [STEP 3] Waiting for login form...
INFO - [STEP 4] Filling email...
INFO - [STEP 5] Filling password...
INFO - [STEP 6] Submitting login form...
INFO - [STEP 7] Login successful - main menu appeared
INFO - [STEP 1] Navigating to bonds page...
INFO - [STEP 2] Waiting for filters to load...
INFO - [STEP 3] Clicking OFZ filter button...
INFO - [STEP 4] Extracting token from API request...
INFO - Token extracted: eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...
INFO - [STEP 5] Extracting cookies...
INFO - Extracted 5 cookies
INFO - Token expires at: 2026-02-04T15:30:45.123Z
INFO - Successfully saved data to db.json
INFO - ============================================================
INFO - Parsing completed successfully!
INFO - Token: Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...
INFO - Cookies count: 5 cookies
INFO - Expires at: 2026-02-04T15:30:45.123Z
INFO - ============================================================
INFO - Browser closed
INFO - Playwright stopped
Parsing successful!
Token: Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...
Cookies length: 450 chars
```

### Test 2: Check `db.json` Content

After successful parsing, verify the database file:

```bash
cat db.json
```

**Expected structure:**

```json
{
  "token": "Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
  "cookies": "auth.strategy=local; i18n_redirected=ru; auth._token.local=Bearer%20eyJ...; auth._token_expiration.local=1770183809000; fm_google_auth=X",
  "updated_at": "2026-01-28T15:30:45.789Z",
  "expires_at": "2026-02-04T15:30:45.789Z"
}
```

### Test 3: Validate Token with API Request

Test if the extracted token works with FinanceMarker API:

```bash
# Extract token and cookies from db.json
TOKEN=$(cat db.json | python3 -c "import json, sys; print(json.load(sys.stdin)['token'])")
COOKIES=$(cat db.json | python3 -c "import json, sys; print(json.load(sys.stdin)['cookies'])")

# Make API request
curl -s 'https://financemarker.ru/api/bonds?secgroup=ofz&limit=5&offset=0' \
  -H "authorization: $TOKEN" \
  -b "$COOKIES" \
  -H "accept: application/json" \
  -H "user-agent: Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36" | python3 -m json.tool
```

**Expected:** JSON response with bonds data (not an error)

### Test 4: FastAPI Integration Test

Start the FastAPI server and test the endpoints:

```bash
# Start the server
uvicorn main:app --reload
```

In another terminal, test the endpoints:

```bash
# 1. Health check
curl http://localhost:8000/health

# Expected response:
# {
#   "status": "healthy",
#   "timestamp": "2026-01-28T15:30:45.789Z",
#   "db_exists": true,
#   "db_has_data": true
# }

# 2. Get auth data
curl http://localhost:8000/auth

# Expected response:
# {
#   "token": "Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
#   "cookies": "auth.strategy=local; i18n_redirected=ru; ...",
#   "updated_at": "2026-01-28T15:30:45.789Z",
#   "expires_at": "2026-02-04T15:30:45.789Z"
# }

# 3. Manual refresh (triggers parsing)
curl -X POST http://localhost:8000/refresh

# Expected response:
# {
#   "status": "success",
#   "message": "Authentication data refreshed successfully",
#   "timestamp": "2026-01-28T15:31:00.123Z"
# }
```

### Test 5: Docker Testing

Build and run in Docker:

```bash
# Build the image
docker-compose build

# Run the container
docker-compose up

# Check logs
docker-compose logs -f parser

# Test API endpoints (in another terminal)
curl http://localhost:8000/health
curl http://localhost:8000/auth

# Stop container
docker-compose down
```

## Debugging

### Enable Visual Browser Mode

For debugging, you can see the browser in action:

1. Edit `.env`:
   ```bash
   PLAYWRIGHT_HEADLESS=false
   ```

2. Run parser:
   ```bash
   python parser.py
   ```

You will see the browser window opening and performing all actions.

### Check Error Screenshots

If parsing fails, a screenshot is automatically saved:

```bash
ls -la error_*.png
```

View the screenshot to see what went wrong.

### Increase Timeout

If you have slow internet connection:

```bash
# In .env
PLAYWRIGHT_TIMEOUT=60000  # 60 seconds
```

### Check Logs

All actions are logged with timestamps:

```bash
# Run with verbose logging
LOG_LEVEL=DEBUG python parser.py
```

## Common Issues

### Issue 1: "Login failed"

**Symptoms:** Parser fails at login step

**Solutions:**
- Verify credentials in `.env` are correct
- Check if FinanceMarker website structure changed
- Enable headless=false to see what's happening
- Check if captcha appeared (not implemented yet)

### Issue 2: "Authorization header not found"

**Symptoms:** Parser logs in successfully but fails to extract token

**Solutions:**
- FinanceMarker might have changed their API structure
- Check network tab in browser to see the actual API request format
- Update selectors in `_navigate_and_intercept_token()` if needed

### Issue 3: "Timeout waiting for selector"

**Symptoms:** Parser times out waiting for an element

**Solutions:**
- Increase timeout in `.env`: `PLAYWRIGHT_TIMEOUT=60000`
- Check if website structure changed
- Verify internet connection is stable

### Issue 4: Empty `db.json`

**Symptoms:** File exists but has no data or invalid data

**Solutions:**
- Check if `db.json.backup` exists and restore from it
- Re-run parser: `python parser.py`
- Check file permissions

### Issue 5: playwright-stealth Import Error

**Symptoms:** `ImportError: cannot import name 'stealth_async'`

**Solution:**
- This has been fixed in the code
- The library uses `Stealth` class with `apply_stealth_async()` method
- If you encounter this, ensure you have the latest version of the code

## Performance Testing

### Measure Parsing Time

```bash
time python parser.py
```

**Expected time:** 15-30 seconds (depends on internet speed)

### Memory Usage

```bash
# Monitor memory during parsing
/usr/bin/time -l python parser.py 2>&1 | grep "maximum resident set size"
```

## Scheduler Testing

The scheduler runs automatically when FastAPI starts, but you can test it manually:

```bash
# Run scheduler standalone
python scheduler.py
```

Press Ctrl+C to stop after verifying it starts correctly.

## Security Checklist

- [ ] `.env` file is in `.gitignore`
- [ ] `db.json` is in `.gitignore`
- [ ] No credentials in source code
- [ ] Passwords are not logged
- [ ] Token is not fully logged (only first 50 chars)

## Success Criteria

All tests pass if:

1. ✅ Parser completes without errors
2. ✅ `db.json` is created with valid structure
3. ✅ Token and cookies are present
4. ✅ Token works with FinanceMarker API
5. ✅ FastAPI endpoints return correct data
6. ✅ Scheduler starts without errors
7. ✅ Docker container runs successfully

## Next Steps

After successful testing:

1. Set `PLAYWRIGHT_HEADLESS=true` for production
2. Configure scheduler time in `.env` if needed
3. Deploy using `docker-compose up -d`
4. Monitor logs regularly
5. Set up alerts for parsing failures

## Troubleshooting Contact

If you encounter issues not covered here:

1. Check logs with `LOG_LEVEL=DEBUG`
2. Save screenshot on error (automatic)
3. Review FinanceMarker website for changes
4. Update selectors if website structure changed

---

**Note:** This parser is designed for personal use only. Ensure compliance with FinanceMarker's terms of service.
