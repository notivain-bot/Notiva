FROM python:3.12-slim
WORKDIR /app
COPY server.py requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt
COPY public /app/public
RUN mkdir -p /app/data && chown -R 10001:10001 /app
USER 10001:10001
ENV PORT=8080 NOTIVA_SECURE_COOKIE=1 NOTIVA_DB=/app/data/notiva.sqlite3
VOLUME ["/app/data"]
EXPOSE 8080
CMD ["python", "server.py"]
