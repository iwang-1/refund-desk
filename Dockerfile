FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir flask boto3 gunicorn
COPY api ./api
USER 65534
ENV PYTHONUNBUFFERED=1
CMD ["gunicorn", "-w", "2", "-b", "0.0.0.0:8080", "api.wsgi:app"]
