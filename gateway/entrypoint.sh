#!/bin/sh
# Arranca el exporter en segundo plano y Alloy en primer plano.
# Si cualquiera de los dos muere, el contenedor termina y la plataforma lo reinicia.
python3 -u /app/exporter.py &
EXPORTER_PID=$!
/bin/alloy run /etc/alloy/config.alloy --storage.path=/tmp/alloy &
ALLOY_PID=$!
while kill -0 "$EXPORTER_PID" 2>/dev/null && kill -0 "$ALLOY_PID" 2>/dev/null; do
  sleep 5
done
echo "Un proceso ha terminado; saliendo para que la plataforma reinicie el contenedor"
exit 1
