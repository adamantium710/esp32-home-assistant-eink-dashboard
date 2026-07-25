ARG BUILD_FROM=ghcr.io/home-assistant/base:latest
FROM ${BUILD_FROM}

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apk add --no-cache python3 py3-pip zlib font-dejavu font-noto \
    && apk add --no-cache --virtual .build-deps build-base zlib-dev \
    && mkdir -p /tmp/pip-cache
WORKDIR /app
COPY requirements.txt .
RUN pip3 install --no-cache-dir --break-system-packages -r requirements.txt \
    && apk del .build-deps \
    && rm -rf /tmp/pip-cache

COPY renderer ./renderer
COPY config ./config
COPY run.sh /run.sh
RUN chmod a+x /run.sh

EXPOSE 8080
CMD ["/run.sh"]
