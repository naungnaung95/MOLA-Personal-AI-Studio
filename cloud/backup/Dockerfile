FROM postgres:16-alpine
RUN apk add --no-cache python3 py3-pip && python3 -m venv /opt/venv && \
    /opt/venv/bin/pip install --no-cache-dir 'boto3>=1.36,<2' 'cryptography>=45,<51'
ENV PATH="/opt/venv/bin:$PATH" PYTHONUNBUFFERED=1
WORKDIR /backup
COPY backup.py .
USER postgres
ENTRYPOINT ["python", "backup.py"]
CMD ["run"]
