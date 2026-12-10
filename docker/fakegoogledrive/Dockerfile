FROM python:3.12-slim
WORKDIR /srv
RUN pip install --no-cache-dir Flask==3.1.2 gunicorn==23.0.0
COPY app.py ./
CMD ["gunicorn", "--bind", "0.0.0.0:443", "--certfile", "/certs/server.crt", "--keyfile", "/certs/server.key", "--threads", "8", "--timeout", "600", "--access-logfile", "-", "--access-logformat", "%(m)s %(U)s %(s)s", "app:app"]
