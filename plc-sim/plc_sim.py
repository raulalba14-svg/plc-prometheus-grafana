"""
PLC simulado: cinta transportadora con servidor Modbus TCP.

Mapa de registros (holding registers, función 03):
  HR0  estado           0 = parado, 1 = marcha, 2 = fallo
  HR1  velocidad        m/min  x10   (305 = 30,5 m/min)
  HR2  temp. motor      °C     x10
  HR3  corriente motor  A      x10
  HR4  contador palés   palabra alta (32 bits en 2 registros)
  HR5  contador palés   palabra baja
  HR6  código de fallo  0 = sin fallo, 1 = térmico, 2 = atasco, 3 = variador
"""
import asyncio
import logging
import random

from pymodbus.datastore import (
    ModbusSequentialDataBlock,
    ModbusServerContext,
    ModbusSlaveContext,
)
from pymodbus.server import StartAsyncTcpServer

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
log = logging.getLogger("plc-sim")

PARADO, MARCHA, FALLO = 0, 1, 2
VEL_NOMINAL = 30.0      # m/min
TEMP_AMBIENTE = 25.0    # °C
TEMP_TRABAJO = 62.0     # °C a la que se estabiliza en marcha
PROB_FALLO = 0.0003     # probabilidad de atasco/variador por segundo en marcha (~1 cada hora)
PROB_SOBRECARGA = 0.00015  # probabilidad de que empiece una sobrecarga (~1 cada 2 h)
TEMP_DISPARO = 80.0     # °C a la que salta el térmico


class Cinta:
    def __init__(self):
        self.estado = MARCHA
        self.velocidad = 0.0
        self.temperatura = TEMP_AMBIENTE
        self.corriente = 0.0
        self.palets = 0
        self.fallo = 0
        self.segundos_en_estado = 0
        self.duracion_parada = 0
        self.segundos_desde_palet = 0.0
        self.sobrecarga = 0     # segundos que le quedan a la sobrecarga en curso
        self.temp_sobrecarga = TEMP_TRABAJO

    def cambiar_estado(self, nuevo, fallo=0, duracion=0):
        self.estado = nuevo
        self.fallo = fallo
        self.duracion_parada = duracion
        self.segundos_en_estado = 0
        log.info("Estado -> %s (fallo %s)", ["PARADO", "MARCHA", "FALLO"][nuevo], fallo)

    def paso(self):
        """Avanza la simulación 1 segundo."""
        self.segundos_en_estado += 1

        if self.estado == MARCHA:
            # Rampa de arranque y pequeño ruido de velocidad
            self.velocidad += (VEL_NOMINAL - self.velocidad) * 0.3
            self.velocidad += random.uniform(-0.4, 0.4)
            # Sobrecarga ocasional (rodillo duro, palé pesado...): sube corriente y temperatura
            if self.sobrecarga == 0 and random.random() < PROB_SOBRECARGA:
                self.sobrecarga = random.randint(240, 600)
                self.temp_sobrecarga = random.uniform(72, 90)  # no todas acaban disparando el térmico
                log.info("Empieza sobrecarga del motor")
            objetivo = self.temp_sobrecarga if self.sobrecarga else TEMP_TRABAJO
            extra = 2.5 if self.sobrecarga else 0.0
            if self.sobrecarga:
                self.sobrecarga -= 1
            # El motor se calienta poco a poco hacia su temperatura objetivo
            self.temperatura += (objetivo - self.temperatura) * 0.01
            self.corriente = 4.2 + extra + self.velocidad * 0.05 + random.uniform(-0.15, 0.15)
            # Un palé cada ~8 s a velocidad nominal
            self.segundos_desde_palet += self.velocidad / VEL_NOMINAL
            if self.segundos_desde_palet >= 8:
                self.segundos_desde_palet = 0
                self.palets = (self.palets + 1) % 2**32
            # El térmico salta por temperatura, no al azar
            if self.temperatura >= TEMP_DISPARO:
                self.sobrecarga = 0
                self.cambiar_estado(FALLO, 1, random.randint(240, 420))  # hay que dejarlo enfriar
            # Atasco o fallo de variador, aleatorios
            elif random.random() < PROB_FALLO:
                codigo = random.choice([2, 2, 3])  # el atasco es el más habitual
                self.cambiar_estado(FALLO, codigo, random.randint(60, 240))
            # Parada programada de vez en cuando (cambio de formato, limpieza...)
            elif self.segundos_en_estado > 900 and random.random() < 0.0005:
                self.cambiar_estado(PARADO, 0, random.randint(60, 180))
        else:
            # Parado o en fallo: frena y se enfría
            self.velocidad *= 0.3
            if self.velocidad < 0.1:
                self.velocidad = 0.0
            self.temperatura += (TEMP_AMBIENTE - self.temperatura) * 0.01
            self.corriente = 0.0 if self.velocidad == 0 else self.corriente * 0.5
            if self.segundos_en_estado >= self.duracion_parada:
                self.cambiar_estado(MARCHA)

    def registros(self):
        return [
            self.estado,
            int(max(self.velocidad, 0) * 10),
            int(self.temperatura * 10),
            int(max(self.corriente, 0) * 10),
            (self.palets >> 16) & 0xFFFF,
            self.palets & 0xFFFF,
            self.fallo,
        ]


async def ciclo_plc(contexto, cinta):
    """Equivalente al ciclo de scan del PLC: calcula y escribe los registros."""
    while True:
        cinta.paso()
        contexto[0].setValues(3, 0, cinta.registros())  # 3 = holding registers
        await asyncio.sleep(1)


async def main():
    esclavo = ModbusSlaveContext(hr=ModbusSequentialDataBlock(0, [0] * 100))
    contexto = ModbusServerContext(slaves=esclavo, single=True)
    cinta = Cinta()
    asyncio.create_task(ciclo_plc(contexto, cinta))
    log.info("PLC simulado escuchando en Modbus TCP :5020")
    await StartAsyncTcpServer(context=contexto, address=("0.0.0.0", 5020))


if __name__ == "__main__":
    asyncio.run(main())
