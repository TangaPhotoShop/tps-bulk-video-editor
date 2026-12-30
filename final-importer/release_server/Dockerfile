FROM python:3.12-slim
WORKDIR /app
COPY service.py /app/service.py
COPY releases/ /app/releases/
USER 65534:65534
EXPOSE 8080
CMD ["python", "-u", "service.py"]
