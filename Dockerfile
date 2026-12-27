FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir --require-hashes -r requirements.txt \
 && groupadd --system --gid 10001 betty \
 && useradd --system --uid 10001 --gid betty --create-home --home-dir /home/betty betty
COPY *.py ./
COPY iso4217.txt ./
COPY sample_biller ./sample_biller
COPY betty_browser ./betty_browser
COPY static ./static
RUN python paperlibs.py
# The word counter's table is fetched here, once. A copy with no way out still starts.
ENV TIKTOKEN_CACHE_DIR=/app/tiktoken
RUN python -c "import tiktoken; tiktoken.get_encoding('cl100k_base')" && chmod -R a+rX /app/tiktoken
COPY seeds ./seeds
COPY lists ./lists
COPY extension ./extension
COPY LICENSE NOTICE.md SECURITY.md SECURITY-AUDIT-2026-12.md README.md HANDOFF.md ./
# Root only for the data folders. The start command drops to betty.
# The base image ships setuid tools. Clear that bit so none remain.
RUN find / -xdev -perm -4000 -exec chmod u-s {} +
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('PORT','8080')+'/api/health', timeout=3)"
CMD ["sh", "-c", "python /app/claim_data.py && exec setpriv --reuid=10001 --regid=10001 --init-groups --no-new-privs uvicorn server:app --host 0.0.0.0 --port ${PORT:-8080}"]
