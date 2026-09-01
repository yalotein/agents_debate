FROM python:3.11-slim

LABEL maintainer="Agent Debate Team" \
      version="0.1.0" \
      description="Agent Debate - Multi-Agent Debate Platform"

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        gcc \
        g++ \
        && rm -rf /var/lib/apt/lists/*

# Copy requirements first for caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Install Streamlit separately (not in requirements.txt)
RUN pip install --no-cache-dir streamlit

# Copy application files
COPY agents_debate/ ./agents_debate/
COPY gui/ ./gui/
COPY pyproject.toml .
COPY README.md .

# Create output directory
RUN mkdir -p /app/outputs

# Create non-root user
RUN groupadd -r appuser && \
    useradd -r -g appuser appuser && \
    chown -R appuser:appuser /app

# Switch to non-root user
USER appuser

# Expose Streamlit default port
EXPOSE 8501

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8501/_stcore/health || exit 1

# Run Streamlit app
ENTRYPOINT ["streamlit", "run"]
CMD ["gui/app.py", "--server.headless", "true", "--server.port", "8501"]
