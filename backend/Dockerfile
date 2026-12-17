# FUTURE(0.2): replace the placeholder with the real Django image (uv sync, gunicorn).
FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN useradd --create-home --uid 10001 app
WORKDIR /app
COPY placeholder_server.py /app/placeholder_server.py
USER app
EXPOSE 8000
CMD ["python", "placeholder_server.py", "serve"]
