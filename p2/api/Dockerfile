FROM python:3.12-slim

WORKDIR /app

COPY p2/api/requirements.txt p2-requirements.txt
COPY p1/requirements.txt p1-requirements.txt

RUN pip install --upgrade pip && \
     pip install --no-cache-dir -r p2-requirements.txt -r p1-requirements.txt

COPY p1/ /app/p1
COPY p2/api/ /app/

ENV PYTHONPATH=/app/p1

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]