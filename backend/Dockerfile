FROM python:3.13-slim-bookworm

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt requirements-deploy.txt ./
RUN python -m pip install -r requirements-deploy.txt

COPY . .

RUN useradd --create-home --uid 10001 equiz
USER equiz

CMD ["python", "railway_start.py"]
