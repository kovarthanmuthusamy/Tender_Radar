# Tender radar: one run of the agent per container start.
#   docker build -t tender-radar .
#   docker run --rm --user "$(id -u):$(id -g)" -e ANTHROPIC_API_KEY -v "$PWD/runs:/app/runs" tender-radar
# --user lets the container write to the mounted runs/ folder on Linux.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
RUN useradd --create-home --uid 10001 radar

# Exact library versions first, so this layer is reused when only the code changes.
COPY requirements.lock ./
RUN pip install --no-deps -r requirements.lock

COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-deps .

# Settings only. The API key is never copied in: it is passed at run time.
COPY config/product_profile.toml config/model.toml config/assessment.toml \
     config/document_sites.toml config/bidder_rules.toml ./config/
COPY config/prompts ./config/prompts

RUN mkdir /app/runs && chown radar:radar /app/runs
USER radar
VOLUME ["/app/runs"]

ENTRYPOINT ["python", "-m", "tender_radar"]
CMD []
