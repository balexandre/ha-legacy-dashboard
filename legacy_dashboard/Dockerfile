ARG BUILD_FROM=ghcr.io/home-assistant/amd64-base:latest
FROM ${BUILD_FROM}
RUN apk add --no-cache python3 py3-aiohttp py3-markdown tzdata
COPY app /app
WORKDIR /app
CMD ["python3", "-u", "/app/server.py"]
