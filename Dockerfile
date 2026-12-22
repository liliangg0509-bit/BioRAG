FROM python:3.13-slim
WORKDIR /app
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock
COPY app app
COPY upstream upstream
COPY frontend frontend
COPY tests tests
RUN mkdir .run && chown 10001 .run
USER 10001
ENV BIO_BIND=0.0.0.0 PYTHONDONTWRITEBYTECODE=1
CMD ["python", "-m", "app"]
