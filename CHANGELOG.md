# Changelog

## [Unreleased] - 2026-01-28

### Fixed
- **playwright-stealth Import Error**: Fixed incorrect import `stealth_async` to use proper `Stealth` class API
  - Changed from: `from playwright_stealth import stealth_async`
  - Changed to: `from playwright_stealth import Stealth`
  - Updated usage to: `stealth_config = Stealth(); await stealth_config.apply_stealth_async(page)`
  - This fixes the `ImportError: cannot import name 'stealth_async'` issue

### Changed
- **Viewport Resolution**: Changed from 1920x1080 to 1440x900 (standard MacBook resolution)
  - More realistic browser dimensions
  - Matches common laptop screen sizes
  - Updated mouse movement coordinates accordingly (100-1340, 100-800)
- **Docker Configuration**:
  - Removed obsolete `version` attribute from docker-compose.yml
  - **Properly implemented multi-stage Docker build**:
    - Stage 1 (builder): Install dependencies with uv sync
    - Stage 2 (runtime): Copy only .venv to Playwright image
    - Use official uv binary: `COPY --from=ghcr.io/astral-sh/uv:latest`
    - Cache mounts for faster rebuilds
    - Clean up unnecessary files from .venv (__pycache__, *.pyc, etc.)
  - Fixed health check port mismatch (8000 → 8111)
  - Added explicit .env file volume mount (read-only)
  - Created logs directory with .gitkeep

### Added
- **Makefile**: Convenient commands for building and managing Docker containers
  - `make build-base` - Build base image with dependencies
  - `make build` - Quick build when code changes
  - `make dev` - Development workflow (build + up + logs)
  - `make quick` - Quick restart after code changes
  - 30+ useful commands for development and operations
- **Split Dockerfile architecture**:
  - `Dockerfile.baseimage` - Heavy base image with all dependencies (build rarely)
  - `Dockerfile` - Light app image with only code (build frequently)
  - Faster rebuilds during development
- Complete parser implementation with 7-step authentication flow
- Human behavior simulation (mouse movement, typing delays)
- Token extraction via API request interception
- JWT parsing for expiration time
- Comprehensive error handling with screenshots
- Detailed logging with step indicators
- TESTING.md - Complete testing guide
- QUICKSTART.md - Quick start instructions
- IMPLEMENTATION_SUMMARY.md - Technical documentation
- CHANGELOG.md - This file

### Changed
- Refactored `parse()` method with proper Playwright lifecycle
- Removed unused methods: `_setup_browser()`, `_extract_token_from_storage()`, `_extract_token_from_cookies()`
- Updated all documentation with correct API usage

### Security
- All credentials stored in `.env` (gitignored)
- Tokens stored in `db.json` (gitignored)
- Passwords never logged
- Headless browser mode by default
- Non-root Docker user

## Notes

### Dependencies
- Python 3.12+
- playwright>=1.57.0
- playwright-stealth>=2.0.1 (uses class-based API)
- fastapi>=0.128.0
- apscheduler>=3.11.2
- aiofiles>=25.1.0
- pydantic>=2.12.5
- pydantic-settings>=2.12.0

### Playwright Stealth API

The `playwright-stealth` library has evolved and now uses a class-based API:

```python
# Old (incorrect)
from playwright_stealth import stealth_async
await stealth_async(page)

# New (correct)
from playwright_stealth import Stealth
stealth_config = Stealth()
await stealth_config.apply_stealth_async(page)
```

This provides better configuration options and follows modern Python async patterns.
