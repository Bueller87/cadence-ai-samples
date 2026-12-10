FROM python:3.13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/* \
    && useradd -m -u 1000 -s /bin/bash agent

WORKDIR /app
COPY requirements-sandbox.txt /app/requirements-sandbox.txt
# Optionally supply an extra CA bundle for TLS-inspecting proxies during
# pip install via BuildKit `--secret id=pip_cert,src=...`; this is a no-op when
# omitted and leaves no certificate in the final image.
RUN --mount=type=secret,id=pip_cert,target=/run/secrets/pip_cert \
    if [ -s /run/secrets/pip_cert ]; then \
        cat /etc/ssl/certs/ca-certificates.crt /run/secrets/pip_cert > /tmp/pip-ca.pem \
        && export PIP_CERT=/tmp/pip-ca.pem; \
    fi \
    && pip install --no-cache-dir -r /app/requirements-sandbox.txt \
    && rm -f /tmp/pip-ca.pem
COPY runtime_server.py /app/runtime_server.py
COPY sandbox_agent.py /app/sandbox_agent.py
RUN chown -R agent:agent /app

USER agent
EXPOSE 8888
CMD ["python", "/app/runtime_server.py"]
