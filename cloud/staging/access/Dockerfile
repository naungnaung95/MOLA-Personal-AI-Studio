FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir 'PyJWT[crypto]>=2.10.1,<3'
COPY gate.py .
USER 10001
CMD ["python", "gate.py"]
