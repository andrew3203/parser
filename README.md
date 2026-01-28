# DeepBriefParser

Secure authentication token parser for FinanceMarker using Playwright automation. Automatically extracts and refreshes Bearer tokens and cookies on a daily schedule.

## Features

- **Automated Parsing**: Daily scheduled extraction of authentication tokens using Playwright
- **Secure Storage**: Environment-based credentials management with pydantic-settings
- **REST API**: FastAPI endpoints for retrieving current authentication data
- **Stealth Mode**: playwright-stealth integration to avoid bot detection
- **Docker Ready**: Complete containerization with pre-configured Playwright browsers
- **Robust Scheduling**: APScheduler with retry logic and exponential backoff
- **Atomic Operations**: Safe file operations with backups and atomic writes

## Architecture

```
┌─────────────┐
│   Client    │
└──────┬──────┘
       │ GET /auth
       ↓
┌─────────────────┐      ┌──────────────┐
│  FastAPI Server │ ───→ │   db.json    │
│    (main.py)    │ read │ (tokens)     │
└─────────────────┘      └──────┬───────┘
                                 ↑ update
                          ┌──────┴───────┐
                          │   Parser     │
                          │  (parser.py) │
                          └──────┬───────┘
                                 │ scheduled
                          ┌──────┴────────┐
                          │  APScheduler  │
                          │ (scheduler.py)│
                          └───────────────┘
```

## Project Structure

```
DeepBriefParser/
├── main.py              # FastAPI application with endpoints
├── parser.py            # Playwright-based authentication parser
├── scheduler.py         # APScheduler configuration
├── config.py            # Application settings (pydantic-settings)
├── db.json              # Token storage (gitignored)
├── .env                 # Environment variables (gitignored)
├── .env.example         # Environment template
├── Dockerfile           # Docker image with Playwright
├── docker-compose.yml   # Container orchestration
├── .dockerignore        # Docker build exclusions
├── pyproject.toml       # Python dependencies
└── README.md            # This file
```

## Installation

### Prerequisites

- Python 3.12+
- Docker & Docker Compose (for containerized deployment)

### Local Development Setup

1. **Clone the repository**

```bash
git clone <repository-url>
cd DeepBriefParser
```

2. **Create virtual environment and install dependencies**

```bash
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install using uv (recommended)

uv sync

```

3. **Install Playwright browsers**

```bash
playwright install chromium
```

4. **Configure environment variables**

```bash
cp .env.example .env
# Edit .env with your credentials
```

Required variables in `.env`:
```bash
FINANCEMARKER_LOGIN=your_email@example.com
FINANCEMARKER_PASSWORD=your_secure_password
```

5. **Initialize database**

The `db.json` file is already created with the initial structure. It will be populated after the first successful parsing.

## Usage

### Local Development

Run the FastAPI server with auto-reload:

```bash
uvicorn main:app --reload
```

Or use Python directly:

```bash
python main.py
```

The API will be available at:
- Main API: http://localhost:8000
- Interactive docs: http://localhost:8000/docs
- Alternative docs: http://localhost:8000/redoc

### Docker Deployment

1. **Build and start the container**

```bash
docker-compose up --build
```

2. **Run in background (production)**

```bash
docker-compose up -d
```

3. **View logs**

```bash
docker-compose logs -f
```

4. **Stop the container**

```bash
docker-compose down
```

## API Endpoints

### GET `/health`

Check service health and database status.

**Response:**
```json
{
  "status": "healthy",
  "timestamp": "2026-01-28T12:00:00.000Z",
  "db_exists": true,
  "db_has_data": true
}
```

### GET `/auth`

Retrieve current authentication token and cookies.

**Response:**
```json
{
  "token": "Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
  "cookies": "auth.strategy=local; i18n_redirected=ru; ...",
  "updated_at": "2026-01-28T12:34:56.789Z",
  "expires_at": "2026-02-04T12:34:56.789Z"
}
```

**Status Codes:**
- `200` - Success
- `404` - Database not found or empty
- `500` - Server error

### POST `/refresh`

Manually trigger parsing to refresh authentication data.

**Response:**
```json
{
  "status": "success",
  "message": "Authentication data refreshed successfully",
  "timestamp": "2026-01-28T12:34:56.789Z"
}
```

**Status Codes:**
- `200` - Success
- `500` - Parsing failed

## Configuration

All configuration is managed through environment variables (`.env` file):

| Variable | Default | Description |
|----------|---------|-------------|
| `FINANCEMARKER_LOGIN` | *required* | Login email for FinanceMarker |
| `FINANCEMARKER_PASSWORD` | *required* | Password for FinanceMarker |
| `FINANCEMARKER_URL` | `https://financemarker.ru` | Base URL |
| `PARSER_SCHEDULE_START` | `12` | Start hour for daily parsing (0-23) |
| `PARSER_SCHEDULE_END` | `14` | End hour for daily parsing (0-23) |
| `API_HOST` | `0.0.0.0` | FastAPI bind host |
| `API_PORT` | `8000` | FastAPI bind port |
| `LOG_LEVEL` | `INFO` | Logging level |
| `DB_FILE_PATH` | `db.json` | Database file path |
| `PLAYWRIGHT_HEADLESS` | `true` | Run browser in headless mode |
| `PLAYWRIGHT_TIMEOUT` | `30000` | Playwright timeout (ms) |

## Scheduled Parsing

The parser automatically runs once per day at a random time between `PARSER_SCHEDULE_START` and `PARSER_SCHEDULE_END` hours (UTC timezone).

**Features:**
- Random execution time for unpredictability
- Retry logic with exponential backoff (3 attempts)
- Automatic database updates
- Comprehensive logging

## Security Considerations

1. **Environment Variables**: Never commit `.env` file to version control
2. **Database File**: `db.json` is gitignored as it contains sensitive tokens
3. **Docker Security**: Application runs as non-root user (appuser)
4. **Stealth Mode**: playwright-stealth helps avoid bot detection
5. **HTTPS**: Consider using HTTPS in production for API endpoints
6. **API Authentication**: Current version has no API auth (suitable for internal use)

## Development

### Parser Implementation

The parser template in `parser.py` contains TODO comments for implementing the actual parsing logic:

1. Navigate to FinanceMarker login page
2. Fill in credentials
3. Submit login form
4. Extract Bearer token from:
   - localStorage/sessionStorage
   - Network requests
   - Cookies
5. Format cookies string
6. Save to database

### Testing Parser

Run parser standalone:

```bash
python parser.py
```

### Testing Scheduler

Run scheduler standalone:

```bash
python scheduler.py
```

## Troubleshooting

### Playwright Browser Issues

If you encounter browser-related errors:

```bash
# Reinstall browsers
playwright install chromium

# Check browser installation
playwright install --help
```

### Database Errors

If database is corrupted:

```bash
# Reset database
rm db.json
# Restart application to recreate
```

### Docker Build Issues

If Docker build fails:

```bash
# Clean build without cache
docker-compose build --no-cache

# Check logs
docker-compose logs parser
```

## Logging

Logs include:
- All API requests
- Scheduled parsing events
- Parser actions and errors
- Scheduler status

Log level can be controlled via `LOG_LEVEL` environment variable:
- `DEBUG` - Verbose output
- `INFO` - Standard output (default)
- `WARNING` - Warnings and errors only
- `ERROR` - Errors only
- `CRITICAL` - Critical errors only

## License

This project is for educational and personal use only.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

## Support

For issues and questions, please open an issue in the repository.

---

**Note**: This parser is designed for personal use. Ensure compliance with FinanceMarker's terms of service before using this tool.
