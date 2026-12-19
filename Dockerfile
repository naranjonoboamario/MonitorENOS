FROM python:3.12-slim
WORKDIR /app
COPY app.py index.html sources.json ./
RUN useradd -r monitor
USER monitor
ENV PORT=8080 PYTHONUNBUFFERED=1
EXPOSE 8080
CMD ["python","app.py"]
