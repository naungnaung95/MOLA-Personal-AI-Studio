FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg fonts-noto-core && rm -rf /var/lib/apt/lists/* && mkdir /media-store /provider-state && chown 10001 /media-store /provider-state
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
USER 10001
CMD ["uvicorn","main:app","--host","0.0.0.0","--no-access-log","--forwarded-allow-ips=*"]
