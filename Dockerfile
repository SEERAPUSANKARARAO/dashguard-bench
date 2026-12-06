# DashGuard Bench: reproducible environment (no browser needed: rendering is pure Matplotlib).
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MPLBACKEND=Agg \
    MPLCONFIGDIR=/tmp/mpl

RUN apt-get update && apt-get install -y --no-install-recommends make \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml constraints.txt ./
COPY dashguard ./dashguard
# Exact versions (constraints.txt) so the rendered pixels do not drift with new Matplotlib/Pillow releases.
RUN pip install --no-cache-dir -c constraints.txt -e ".[models,demo,web,dev]"
COPY tests ./tests
COPY app ./app
COPY Makefile README.md ./
COPY docs ./docs

# Default: end-to-end smoke demo (build -> validate -> mutation test -> baselines -> mock eval -> report).
# Real model evaluation needs API keys in env vars (see README).
CMD ["make", "demo"]
