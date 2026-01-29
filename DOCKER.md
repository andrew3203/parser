# Docker Architecture

## Overview

The project uses a **two-stage Docker architecture** for optimal build times:

1. **Dockerfile.baseimage** - Heavy base image with all dependencies (build rarely)
2. **Dockerfile** - Light application image with code only (build frequently)

## Why Split Dockerfiles?

### Problem with Single Dockerfile:
- Every code change triggers full rebuild
- Dependencies reinstall even when unchanged
- Slow development cycle

### Solution with Split Architecture:
- Base image: Build once when dependencies change
- App image: Build fast when code changes
- **10x faster rebuilds** during development

## File Structure

```
DeepBriefParser/
├── Dockerfile.baseimage    # Base image (dependencies + Playwright)
├── Dockerfile              # App image (code only)
├── docker-compose.yml      # Orchestration (unchanged)
└── Makefile                # Build commands
```

## Build Process

### Step 1: Build Base Image (Rarely)

Build when:
- First time setup
- Dependencies changed (pyproject.toml, uv.lock)
- Playwright version upgrade

```bash
make build-base
```

**What it does:**
```dockerfile
# Dockerfile.baseimage
1. Install Python dependencies with uv sync
2. Copy .venv to Playwright image
3. Install Chromium browser
4. Clean up unnecessary files
5. Create non-root user
→ Result: deepbriefparser-base:latest
```

**Time:** ~3-5 minutes (one-time)

### Step 2: Build App Image (Frequently)

Build when:
- Code changes (*.py files)
- Configuration changes (.env, configs)
- Any file in application code

```bash
make build
```

**What it does:**
```dockerfile
# Dockerfile
FROM deepbriefparser-base:latest  # Use pre-built base
1. Copy application code
2. Switch to non-root user
3. Set up health check
→ Result: deepbriefparser:latest
```

**Time:** ~10-30 seconds (fast!)

## Makefile Commands

### Quick Reference

```bash
# First time setup
make build-base          # Build base image
make build              # Build app image
make up                 # Start services

# Development workflow
make dev                # Build + start + logs (all-in-one)
make quick              # Quick restart after code changes
make logs               # View container logs

# When dependencies change
make build-base         # Rebuild base
make build              # Rebuild app
make restart            # Restart services

# Testing
make test-health        # Test /health endpoint
make test-auth          # Test /auth endpoint
make test-refresh       # Trigger manual refresh

# Maintenance
make clean              # Remove containers and app image
make clean-all          # Remove everything including base image
make prune              # Clean unused Docker resources

# Info
make help               # Show all commands
make info               # Show project info
make status             # Show container status
```

## Development Workflows

### First Time Setup

```bash
# 1. Build base image (once)
make build-base

# 2. Build and start
make dev

# 3. Check it's working
make health
```

### Daily Development (Code Changes)

```bash
# Quick workflow
make quick              # Rebuild app + restart + logs

# Or step by step
make build             # Build app (fast!)
make restart           # Restart container
make logs              # View logs
```

### Dependency Update

```bash
# When pyproject.toml or uv.lock changes

# 1. Rebuild base image
make build-base

# 2. Rebuild app
make build

# 3. Restart
make restart
```

### Debugging

```bash
# View logs
make logs              # Follow mode
make logs-tail         # Last 100 lines

# Open shell
make shell             # As appuser
make shell-root        # As root

# Check status
make status            # Container status
make health            # API health check

# View tokens
make view-tokens       # Show db.json content
```

## Image Sizes

### Expected sizes:

```
deepbriefparser-base:latest    ~1.5-2 GB   (with Playwright browser)
deepbriefparser:latest         ~1.5-2 GB   (same + app code ~50MB)
```

### Size breakdown:
- Playwright base image: ~1.2 GB
- Chromium browser: ~200 MB
- Python dependencies: ~100 MB
- Application code: ~1 MB

## Cache Strategy

### Build cache locations:

1. **Docker layer cache**
   - Automatically managed by Docker
   - Speeds up builds when layers unchanged

2. **uv cache mount**
   ```dockerfile
   --mount=type=cache,target=/root/.cache/uv
   ```
   - Persists between builds
   - Avoids re-downloading packages

3. **Bind mounts**
   ```dockerfile
   --mount=type=bind,source=uv.lock,target=uv.lock
   ```
   - Direct file access without copying

## docker-compose.yml Integration

The docker-compose.yml uses the split architecture seamlessly:

```yaml
services:
  parser:
    build:
      context: .
      dockerfile: Dockerfile          # Uses light Dockerfile
```

**No changes needed!** Just use:
- `docker-compose build` - builds app image (expects base image already built)
- `docker-compose up` - starts services

Or use Makefile:
- `make up` - cleaner syntax
- `make dev` - build + up + logs

## Best Practices

### When to rebuild base:

✅ **DO rebuild base when:**
- First time setup
- Dependencies added/removed/updated
- Playwright version changed
- System packages changed

❌ **DON'T rebuild base when:**
- Only code changed
- Only .env changed
- Only configs changed
- Only documentation changed

### Efficient development:

```bash
# After git pull (might have dependency changes)
git pull
make build-base   # Just in case
make quick        # Rebuild and restart

# Regular code changes
vim parser.py
make quick        # Fast rebuild

# Check logs continuously
make logs         # Keep in separate terminal
```

## Troubleshooting

### Issue: "Base image not found"

```bash
# Build base image first
make build-base
```

### Issue: "Slow builds"

```bash
# Clean and rebuild with cache
make clean
make build-base
make build
```

### Issue: "Changes not applied"

```bash
# Force rebuild without cache
make build-no-cache
make restart
```

### Issue: "Out of disk space"

```bash
# Clean unused resources
make prune

# Or aggressive cleanup
docker system prune -a
make build-base
make build
```

## Advanced Usage

### Custom base image name:

```bash
# Build with custom name
docker build -f Dockerfile.baseimage -t my-custom-base:v1 .

# Use custom base for app image
docker build --build-arg BASE_IMAGE=my-custom-base:v1 -t my-app .
```

### Build for different environments:

```bash
# Development
make build-base
make build

# Production (with optimizations)
docker build -f Dockerfile.baseimage \
  --target baseimage \
  -t deepbriefparser-base:prod .
```

## Summary

### Architecture Benefits:

✅ **Fast rebuilds** - 10x faster for code changes  
✅ **Clear separation** - Dependencies vs application code  
✅ **Easy maintenance** - Update base independently  
✅ **Cache efficiency** - Better Docker layer caching  
✅ **Simple workflow** - Makefile abstracts complexity  

### Quick Commands:

```bash
make build-base    # When dependencies change
make quick         # When code changes (most common)
make dev           # All-in-one development
make help          # See all commands
```

---

**Need help?** Run `make help` to see all available commands.
