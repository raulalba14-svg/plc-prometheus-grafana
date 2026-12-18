"""
Exporter: lee el PLC por Modbus TCP y publica las variables para Prometheus.

Hace de pasarela: registros crudos -> métricas con nombre, unidad y etiquetas.
Prometheus las recoge en http://<host>:8000/metrics
"""
import logging
import os
import time

from prometheus_client import Gauge, start_http_server
from pymodbus.client import ModbusTcpClient

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
log = logging.getLogger("exporter")

PLC_HOST = os.getenv("PLC_HOST", "localhost")
PLC_PORT = int(os.getenv("PLC_PORT", "5020"))
MAQUINA = os.getenv("MAQUINA", "cinta_01")
PERIODO = float(os.getenv("PERIODO_LECTURA", "2"))

ETIQ = ["maquina"]
comunicacion = Gauge("plc_comunicacion_ok", "1 si la última lectura Modbus fue correcta", ETIQ)
estado = Gauge("plc_cinta_estado", "0 parado, 1 marcha, 2 fallo", ETIQ)
velocidad = Gauge("plc_cinta_velocidad_m_min", "Velocidad de la cinta (m/min)", ETIQ)
temperatura = Gauge("plc_cinta_temperatura_motor_celsius", "Temperatura del motor (°C)", ETIQ)
corriente = Gauge("plc_cinta_corriente_amperios", "Corriente del motor (A)", ETIQ)
palets = Gauge("plc_cinta_palets_contador", "Contador de palés del PLC (acumulado)", ETIQ)
fallo = Gauge("plc_cinta_codigo_fallo", "0 sin fallo, 1 térmico, 2 atasco, 3 variador", ETIQ)


def leer(cliente):
    r = cliente.read_holding_registers(0, 7, slave=1)
    if r.isError():
        raise IOError(r)
    hr = r.registers
    m = MAQUINA
    estado.labels(m).set(hr[0])
    velocidad.labels(m).set(hr[1] / 10)
    temperatura.labels(m).set(hr[2] / 10)
    corriente.labels(m).set(hr[3] / 10)
    palets.labels(m).set((hr[4] << 16) | hr[5])
    fallo.labels(m).set(hr[6])


def main():
    start_http_server(8000)
    log.info("Exporter en :8000/metrics, leyendo PLC %s:%s", PLC_HOST, PLC_PORT)
    cliente = ModbusTcpClient(PLC_HOST, port=PLC_PORT, timeout=2)
    while True:
        try:
            if not cliente.connected:
                cliente.connect()
            leer(cliente)
            comunicacion.labels(MAQUINA).set(1)
        except Exception as e:  # sin comunicación: lo marcamos y reintentamos
            comunicacion.labels(MAQUINA).set(0)
            log.warning("Sin comunicación con el PLC: %s", e)
            cliente.close()
        time.sleep(PERIODO)


if __name__ == "__main__":
    main()
