# PLC simulado → Prometheus → Grafana

> **EN summary:** Real-time telemetry for a simulated conveyor belt. A Python PLC
> simulator serves data over **Modbus TCP**, a custom exporter translates raw
> registers into named metrics, **Prometheus** stores them as time series and
> **Grafana** shows state, availability, throughput and motor health.
> Everything starts with one command (`docker compose up -d`).

![Panel de la cinta](docs/dashboard.png)

## Qué es

La cadena típica de monitorización de una máquina en planta, montada a escala:

```
PLC simulado ──Modbus TCP──▶ exporter ──/metrics──▶ Prometheus ──▶ Grafana
 (cinta 1 s)                 (lee cada 2 s)          (pregunta cada 5 s)
```

| Pieza | Qué hace | Equivalente en planta |
|---|---|---|
| `plc-sim` | Simula una cinta: arranque con rampa, calentamiento del motor, palés, atascos, fallos de variador, sobrecargas y paradas programadas | El PLC |
| `exporter` | Lee los registros Modbus, aplica escalas y publica métricas con nombre, unidad y etiqueta de máquina | Pasarela / driver de comunicaciones |
| `prometheus` | Pregunta al exporter cada 5 s y guarda las series temporales | Histórico (historian) |
| `grafana` | Panel con estado, disponibilidad, palés/hora y variables del motor | SCADA / pantalla de supervisión |

## Mapa de registros Modbus (holding registers)

| Registro | Variable | Escala |
|---|---|---|
| HR0 | Estado: 0 parado, 1 marcha, 2 fallo | – |
| HR1 | Velocidad | m/min ×10 |
| HR2 | Temperatura del motor | °C ×10 |
| HR3 | Corriente del motor | A ×10 |
| HR4–HR5 | Contador de palés (32 bits en dos registros) | – |
| HR6 | Código de fallo: 1 térmico, 2 atasco, 3 variador | – |

## Decisiones que importan

- **Disponibilidad = marcha / (marcha + fallo).** Las paradas programadas
  (limpieza, cambio de formato) no penalizan a la máquina. Muchos paneles las
  mezclan con las averías y la disponibilidad sale mal.
- **El térmico salta por temperatura, no al azar.** Hay sobrecargas que
  calientan el motor; solo algunas superan los 80 °C y disparan el térmico.
  Así la gráfica de temperatura avisa antes del fallo, como en una máquina real.
- **Bit de vida de comunicación** (`plc_comunicacion_ok`): si el exporter pierde
  el PLC, se ve en el panel en lugar de mostrar el último valor congelado.
- **Contador de 32 bits en dos registros**, como lo entrega un PLC real; el
  exporter lo recompone.
- **Grafana se configura sola** (provisioning): fuente de datos y panel están en
  ficheros, no hay que tocar nada a mano.

## Arrancar

Requisito: Docker Desktop.

```bash
docker compose up -d --build   # enciende todo
docker compose down            # apaga todo
```

| Servicio | URL |
|---|---|
| Grafana (`admin` / `admin`) | http://localhost:3000/d/cinta-01 |
| Prometheus | http://localhost:9090 |
| Métricas del exporter | http://localhost:8000/metrics |
| PLC (Modbus TCP) | `localhost:5020` |

## Despliegue en la nube

```
Northflank (Londres, plan gratuito, 24/7)                       Grafana Cloud (Irlanda)
plc-sim ──Modbus TCP privado──▶ pasarela (exporter + Alloy) ──remote_write──▶ Prometheus → Grafana
```

En la nube hay dos servicios: `plc-sim` (`plc-sim/Dockerfile`) y `pasarela`
(`gateway/Dockerfile`), que junta exporter y Alloy en un solo contenedor porque
el plan gratuito permite dos servicios. En planta real también suele ser así:
el PLC por un lado y el equipo pasarela por otro. El puerto Modbus 5020 es
privado, solo la pasarela llega al PLC, y Alloy hace *push* hacia fuera sin
abrir ningún puerto, como cuando la planta está detrás de un firewall. Cada
push a `main` reconstruye y redespliega los dos servicios.

Variables que necesita la pasarela:

| Variable | Qué es |
|---|---|
| `PLC_HOST` / `PLC_PORT` | Dirección del PLC en la red privada |
| `MAQUINA` | Etiqueta de máquina (`cinta_01`) |
| `GRAFANA_CLOUD_PROM_URL` | URL de `remote_write` del Prometheus de Grafana Cloud |
| `GRAFANA_CLOUD_PROM_USER` | ID de la instancia de Prometheus |
| `GRAFANA_CLOUD_TOKEN` | Token con permiso `metrics:write` |

Las credenciales van como variables secretas en la plataforma, nunca en el
repositorio (en local, en `.env`; ver `.env.example`).

## Métricas publicadas

```
plc_comunicacion_ok{maquina="cinta_01"}
plc_cinta_estado
plc_cinta_velocidad_m_min
plc_cinta_temperatura_motor_celsius
plc_cinta_corriente_amperios
plc_cinta_palets_contador
plc_cinta_codigo_fallo
```

## Próximos pasos

- Enlace público de solo lectura al panel.
- Alertas: temperatura del motor en tendencia ascendente antes del disparo del térmico.
- Varias máquinas con el mismo exporter (la etiqueta `maquina` ya lo permite).
