FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg fonts-dejavu-core && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --uid 10001 media && mkdir -p /var/lib/mediafactory && chown media:media /var/lib/mediafactory
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY mediafactory mediafactory
COPY web web
USER media
ENV MEDIA_ROOT=/var/lib/mediafactory
EXPOSE 8000
CMD ["uvicorn","mediafactory.api:app","--host","0.0.0.0","--port","8000"]
