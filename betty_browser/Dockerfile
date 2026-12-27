# Chromium only. Firefox and WebKit are not installed.
# Bookworm, not floating slim: floating slim is Debian trixie and that install fails.
# Playwright 1.65+ bundles Node.js 26, which needs libatomic1 on slim before install.
FROM python:3.12-slim-bookworm
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app BROWSER_DRIVER=playwright \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
COPY betty_browser/requirements.txt requirements.txt
RUN apt-get update \
 && apt-get install -y --no-install-recommends libatomic1 \
 && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir --require-hashes -r requirements.txt \
 && mkdir -p /ms-playwright \
 && playwright install --with-deps chromium \
 && groupadd --system --gid 10001 betty \
 && useradd --system --uid 10001 --gid betty --create-home --home-dir /home/betty betty \
 && chown -R betty:betty /ms-playwright /home/betty
COPY betty_browser/__init__.py betty_browser/drivers.py betty_browser/server.py betty_browser/page_model.py betty_browser/page_model.schema.json /app/betty_browser/
# The upload root also carries the modules this process imports at startup.
COPY hosts.py /app/hosts.py
COPY outlinecap.py /app/outlinecap.py
COPY lists/public_suffix_list.dat /app/lists/public_suffix_list.dat
COPY extension/page.js /app/extension/page.js
USER betty
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('PORT','3000')+'/health', timeout=3)"
CMD ["sh", "-c", "uvicorn betty_browser.server:app --host 0.0.0.0 --port ${PORT:-3000}"]
