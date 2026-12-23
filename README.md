# ITSM SLA Analytics — Mesa de servicio TI

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-Dashboard-FF4B4B?logo=streamlit&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-Visualización-3F4F75?logo=plotly&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-ETL-150458?logo=pandas&logoColor=white)
![Power BI](https://img.shields.io/badge/Power%20BI-DAX%20%2B%20M-F2C811)

Generador de datos sintéticos, ETL reproducible y dashboard interactivo en **Python + Streamlit + Plotly** para analizar la demanda y el cumplimiento de SLA de una mesa de servicio TI durante 24 meses (**3.003 tickets, 2024–2025**).

> **Datos 100 % sintéticos.** Ningún registro, volumen ni parámetro proviene de una organización real. El dataset se genera con `scripts/generate_synthetic.py` a partir de supuestos típicos de una mesa de ayuda corporativa, con patrones sembrados a propósito para practicar el análisis (ver [Origen de los datos](#origen-de-los-datos-generador-sintético)).

---

## Hallazgos principales

El cumplimiento global de SLA es de **91,9 %** (2.735 de 2.975 tickets evaluados), apenas por encima de la meta del 90 %. Ese promedio oculta cuatro problemas:

**1. La salida de un agente sin reemplazo hundió el SLA durante seis meses.** Con cuatro agentes en la Mesa N1, el cumplimiento fue de **93,9 %**. Entre la salida del Agente 03 (marzo de 2025) y la llegada del Agente 06 (septiembre de 2025) bajó a **86,3 %**, con un mínimo de 75,3 % en junio. Con el equipo completo de nuevo volvió a **93,2 %**. El volumen mensual no cambió: lo que cambió fue la capacidad.

**2. Offboarding, Correo y Onboarding concentran los incumplimientos.**

| Categoría | Tickets evaluados | Fuera de SLA | Cumplimiento |
| --- | ---: | ---: | ---: |
| **Offboarding** | 152 | **44** | **71,1 %** |
| **Correo y buzones** | 276 | **60** | **78,3 %** |
| **Onboarding** | 169 | **29** | **82,8 %** |
| Seguridad y cumplimiento | 54 | 7 | 87,0 % |
| Accesos y permisos | 273 | 24 | 91,2 % |
| Backup y archivos | 164 | 14 | 91,5 % |
| Hardware y equipos | 374 | 22 | 94,1 % |
| Aplicaciones de negocio | 377 | 20 | 94,7 % |
| Licencias y software | 328 | 12 | 96,3 % |
| Red y VPN | 316 | 4 | 98,7 % |

- **Onboarding y offboarding** son el 10,8 % de los tickets evaluados, pero generan el **30 % de los incumplimientos**. Son procesos de varios pasos (paz y salvo, respaldo de la información de quien se va, retiro de accesos, entrega de equipo) medidos con el SLA genérico de un requerimiento simple. **Recomendación:** definir un SLA propio y un flujo por etapas para estos procesos.
- **Correo y buzones depende de terceros.** De sus 60 incumplimientos, **54 tienen causa externa**: caídas del proveedor de correo en la nube (tres eventos en el periodo) o cambios de configuración que esperan la aprobación de Seguridad e Infraestructura. Sin esos tickets, Correo cumple el **97,1 %**. **Recomendación:** pausar el reloj del SLA mientras el ticket espera a un tercero y reportar aparte el SLA del proveedor.

**3. El dato de prioridad Crítica está sesgado por Correo.** Los tickets críticos cumplen solo el **75,2 %**, pero 157 de los 218 son de correo (el 57 % de los tickets de correo nace como crítico, frente al 2,2 % del resto). Sin Correo, los críticos cumplen el **95,1 %**. Es un ejemplo de cómo un promedio por una dimensión puede esconder el efecto de otra. **Recomendación:** revisar si todo incidente de correo debe registrarse como crítico.

**4. Backlog huérfano.** Quedan **3 tickets abiertos y vencidos** asignados al agente que salió en marzo de 2025. **Recomendación:** reasignar el backlog como parte del proceso de salida de un agente.

> Estos resultados describen el dataset sintético publicado y sirven para practicar el análisis; no describen ninguna operación real. Si se regenera el dataset con otra semilla o con otros parámetros, las cifras cambian.

---

## Caso de negocio

Una operación de soporte no necesita solamente contar tickets. Necesita responder preguntas accionables:

- ¿El volumen está creciendo y cómo evoluciona el cumplimiento del SLA?
- ¿Qué categorías concentran los vencimientos, no solo la demanda?
- ¿Dónde ajustar cobertura, automatización o escalamiento?
- ¿Qué prioridades y canales presentan más riesgo?
- ¿En qué días y horas conviene reforzar la operación?

El dashboard cubre ese problema con tres productos analíticos:

1. **KPIs ejecutivos** de volumen, backlog, SLA y solicitantes únicos.
   ![Resumen Ejecutivo del Dashboard](assets/tab_ejecutivo.png)
2. **Diagnóstico de demanda** mediante Pareto y mapa de calor por día y hora.
   ![Demanda y Pareto](assets/tab_pareto.png)
3. **Gestión de riesgo** por categoría, prioridad y canal.
   ![Riesgo y SLA](assets/tab_sla.png)

Filtros globales: rango de fechas, prioridad, categoría y canal. La meta visual de SLA está configurada en `SLA_TARGET = 90.0`.

---

## Versión en Power BI

El mismo análisis está recreado en **Power BI**, con la transformación en **Power Query (M)** y las métricas en **DAX**. Los resultados coinciden con los del dashboard de Streamlit: 3.003 tickets, 91,9 % de SLA y un backlog de 4.

![Resumen Ejecutivo en Power BI](assets/powerbi_dashboard.png)

- **Modelo estrella:** `FactTickets` con cinco dimensiones (fecha, agente, categoría, prioridad y solicitante).
- **Fechas con varios papeles:** radicación, vencimiento y solución sobre una sola `DimFecha`, con `USERELATIONSHIP` y un grupo de cálculo para cambiar la fecha de análisis.
- **Medidas DAX:** % de SLA, variación contra el año anterior, mediana de horas de resolución y backlog semiaditivo.
- **Seguridad de nivel de fila (RLS):** el rol dinámico `Jefe por Correo` muestra a cada jefe solo los tickets de su área, según una tabla de permisos y `USERPRINCIPALNAME()`.
- **Publicación:** informe, panel y app con audiencias en el servicio Power BI (requiere inicio de sesión).

**Cómo abrirlo:** descarga [`powerbi/ITSM_SLA.pbix`](powerbi/ITSM_SLA.pbix) y ábrelo con Power BI Desktop (creado con la versión de diciembre de 2026). Ya incluye los datos; al actualizar, los lee del CSV de este repositorio sin credenciales. Para probar el RLS, usa *Modeling → View as*, marca `Jefe por Correo` y *Other user* con `legal@example.com`: deben quedar 186 tickets. Los correos son ficticios.

![Informe visto con el rol de RLS de Legal: 186 tickets](assets/powerbi_rls.png)

*El mismo informe visto por la jefatura de Legal: solo aparecen los 186 tickets de su área.*

---

## Origen de los datos: generador sintético

`scripts/generate_synthetic.py` simula una mesa de servicio de una firma de servicios profesionales (unos 600 empleados, 8 áreas) con una **Mesa N1** de cuatro agentes y un agente de **Infraestructura N2**. Todo es configurable en la parte superior del script, y la semilla (`--seed`, por defecto 2024) hace que el resultado sea reproducible.

**Supuestos base**
- Llegada de tickets con distribución de Poisson, más carga los lunes y entre 9 y 11 a. m., y estacionalidad mensual (picos en enero y julio, valle en diciembre).
- 13 categorías, cada una con su mezcla de prioridad y su proporción de incidentes (INC) y requerimientos (REQ).
- Ventanas de SLA por prioridad: Crítica 4 h, Alta 8 h, Media 24 h, Baja 48 h, Planeación 120 h.
- Tiempo de resolución lognormal, proporcional a la ventana y al esfuerzo de cada categoría.
- Solicitantes con actividad tipo Pareto: pocos usuarios abren muchos tickets.

**Patrones sembrados** (los hallazgos que el análisis debe descubrir)
1. **Rotación:** el Agente 03 sale el 14 de marzo de 2025 y el Agente 06 entra el 1 de septiembre de 2025. Con menos agentes sube la carga y el tiempo de resolución.
2. **Proveedor de correo:** tres caídas del servicio de correo en la nube generan picos de tickets críticos que esperan al proveedor.
3. **Esperas de aprobación:** parte de los requerimientos de correo esperan la validación de Seguridad e Infraestructura.
4. **Onboarding y offboarding:** más esfuerzo con el mismo SLA genérico, más volumen en las temporadas de contratación.
5. **Huérfanos:** los últimos tickets del agente que sale quedan abiertos.

Estos supuestos se inspiran en situaciones comunes en mesas de ayuda; sus valores son inventados.

---

## Arquitectura: Generador → Bronze → Silver/Gold

El flujo sigue una separación en capas (inspirada en la arquitectura Medallion) y desacopla la lógica de cálculo (`src/metrics.py`) de la interfaz (`src/app.py`):

```text
scripts/generate_synthetic.py         → tickets sintéticos con patrones sembrados
      ▼
data/raw/tickets_sinteticos.csv       (capa Bronze)
      │  src/etl.py                   → esquema snake_case + validaciones + features
      ▼
data/processed/tickets_clean.parquet  (capa Silver/Gold)
      │  src/metrics.py               → funciones puras (KPIs, Pareto, SLA, heatmap)
      ▼
src/app.py                            (dashboard Streamlit + Plotly)
```

`src/etl.py` valida la calidad básica y produce el Parquet con:
- tipos consistentes y fechas válidas (descarta vencimientos centinela anteriores al año 2000, si los hay);
- `cumplio_sla` (solo tickets *Cerrada / Solucionado*), `ventana_sla_horas`, `horas_resolucion`, mes, día y hora;
- indicador de horario laboral.

### Columnas del dataset

| Columna | Descripción |
| --- | --- |
| Código nuevo | Identificador del ticket |
| Fecha radicación / Fecha de vencimiento / Fecha solución | `dd/mm/aaaa hh:mm` |
| Vencimiento | `No Vencida` o `Vencida` (SLA al cierre) |
| Estado | `Cerrada / Solucionado`, `Cerrada / Anulada` o `Abierta / Aceptada` |
| Prioridad | Crítica, Alta, Media, Baja, Planeación |
| Grupo / Responsable | `Mesa N1` o `Infraestructura N2` / `Agente NN` |
| Vía | Selfservice, Correo electrónico, Teams |
| Usuario / Área | Solicitante sintético y su área |
| Tipo / Categoria | INC o REQ / 13 categorías |
| Causa externa | `Sí` si el ticket esperó a un proveedor o a una aprobación de otra área |

---

## Cómo ejecutarlo

```bash
pip install -r requirements.txt

python scripts/generate_synthetic.py   # (opcional) regenera data/raw/tickets_sinteticos.csv
python src/etl.py                      # regenera data/processed/tickets_clean.parquet
streamlit run src/app.py               # abre el dashboard
python -m unittest discover tests      # corre las pruebas
```

## Estructura del repositorio

```text
.
├── assets/                      # Capturas de Streamlit y Power BI
├── data/
│   ├── raw/                     # Bronze: CSV sintético
│   └── processed/               # Silver/Gold Parquet
├── powerbi/
│   └── ITSM_SLA.pbix            # Informe y modelo de Power BI
├── scripts/
│   └── generate_synthetic.py    # Generador de datos sintéticos
├── src/
│   ├── app.py                   # Presentación Streamlit
│   ├── etl.py                   # Validación y transformación
│   └── metrics.py               # Métricas reutilizables
├── tests/
│   └── test_metrics.py
└── requirements.txt
```

## Definiciones operativas

- **Cumplimiento SLA:** tickets `Cerrada / Solucionado` con `Vencimiento = No Vencida`.
- **Fuera de SLA:** tickets `Cerrada / Solucionado` con `Vencimiento = Vencida`.
- **Backlog:** tickets cuyo estado no empieza por `Cerrada`.
- **Tickets evaluados:** registros con SLA verdadero o falso; los abiertos y los anulados no entran en el numerador ni en el denominador.
- **Horario laboral:** lunes a viernes, entre 08:00 y 17:59.
