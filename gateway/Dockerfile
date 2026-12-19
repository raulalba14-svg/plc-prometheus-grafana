# Pasarela: exporter (lee el PLC por Modbus) + Alloy (envía a Grafana Cloud) en un solo contenedor.
# Pensado para plataformas con pocos servicios (p. ej. Northflank Sandbox: máximo 2).
FROM grafana/alloy:latest
USER root
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 python3-pip \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY exporter/requirements.txt .
RUN pip3 install --no-cache-dir --break-system-packages -r requirements.txt
COPY exporter/exporter.py .
COPY gateway/config.alloy /etc/alloy/config.alloy
COPY gateway/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh
ENTRYPOINT []
CMD ["/entrypoint.sh"]
