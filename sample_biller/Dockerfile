FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app
COPY requirements.txt .
RUN pip install --no-cache-dir --require-hashes -r requirements.txt \
 && groupadd --system --gid 10001 betty \
 && useradd --system --uid 10001 --gid betty --create-home --home-dir /home/betty betty
COPY __init__.py site.py /app/sample_biller/
USER betty
EXPOSE 8080
CMD ["uvicorn", "sample_biller.site:app", "--host", "0.0.0.0", "--port", "8080"]
