FROM python:3.12-slim

WORKDIR /app

COPY p2/dashboard/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY p2/dashboard/ .

CMD ["python", "main.py"]