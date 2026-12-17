FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

WORKDIR /app

COPY p2/dashboard/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY p2/dashboard/ /app/
COPY bonus/ /app/bonus/

CMD ["python", "main.py"]
