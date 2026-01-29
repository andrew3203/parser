# ============================================================================
# Dockerfile - Application image (uses baseimage)
# Build frequently when code changes: make build
# ============================================================================

# Use pre-built base image with all dependencies
ARG BASE_IMAGE=deepbriefparser-base:latest
FROM ${BASE_IMAGE}

# Copy application code
COPY . .

# Expose FastAPI port
EXPOSE 8111

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8111/health || exit 1

# Run FastAPI application
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8111"]
