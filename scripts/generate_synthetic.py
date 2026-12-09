"""Genera un dataset 100 % sintético de tickets de una mesa de servicio.

Ningún parámetro proviene de una operación real: volúmenes, mezclas, ventanas de SLA
y eventos son inventados y valores típicos de una mesa de ayuda corporativa.
Los "patrones sembrados" (ver PATRONES) existen a propósito para que el dataset tenga
hallazgos que descubrir con analítica.

Uso:  python scripts/generate_synthetic.py  [--seed 2024] [--out data/raw/tickets_sinteticos.csv]
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = PROJECT_ROOT / "data" / "raw" / "tickets_sinteticos.csv"
DATE_FMT = "%d/%m/%Y %H:%M"

START, END = pd.Timestamp("2024-01-01"), pd.Timestamp("2025-12-31 23:59")
BASE_TICKETS_PER_WORKDAY = 4.9

# Estacionalidad mensual (1 = normal): picos en enero y julio por ingresos de personal.
MONTH_FACTOR = {1: 1.20, 2: 1.10, 3: 1.00, 4: 0.95, 5: 1.00, 6: 0.95,
                7: 1.15, 8: 1.05, 9: 1.00, 10: 1.00, 11: 0.95, 12: 0.75}
WEEKDAY_FACTOR = {0: 1.30, 1: 1.10, 2: 1.00, 3: 0.95, 4: 0.80, 5: 0.06, 6: 0.03}
HOUR_WEIGHTS = {7: 4, 8: 9, 9: 13, 10: 12, 11: 10, 12: 6, 13: 6, 14: 9, 15: 9,
                16: 8, 17: 6, 18: 3, 19: 2, 20: 1}

# categoría: (peso, % INC, mezcla de prioridad [Critica, Alta, Media, Baja, Planeacion],
#             factor de esfuerzo = mediana de resolución / ventana SLA)
CATEGORIES = {
    "Hardware y equipos":       (14, 0.45, [0.03, 0.22, 0.50, 0.25, 0.00], 0.35),
    "Aplicaciones de negocio":  (13, 0.40, [0.05, 0.25, 0.55, 0.15, 0.00], 0.35),
    "Licencias y software":     (12, 0.10, [0.00, 0.15, 0.55, 0.30, 0.00], 0.30),
    "Red y VPN":                (11, 0.70, [0.06, 0.30, 0.50, 0.14, 0.00], 0.28),
    "Accesos y permisos":       (9,  0.15, [0.02, 0.25, 0.58, 0.15, 0.00], 0.38),
    "Contraseñas y MFA":        (8,  0.30, [0.02, 0.35, 0.53, 0.10, 0.00], 0.20),
    "Correo y buzones":         (7,  0.55, [0.55, 0.15, 0.25, 0.05, 0.00], 0.30),
    "Backup y archivos":        (6,  0.20, [0.00, 0.15, 0.55, 0.30, 0.00], 0.35),
    "Otros":                    (6,  0.25, [0.00, 0.15, 0.55, 0.30, 0.00], 0.30),
    "Mantenimiento programado": (4,  0.00, [0.00, 0.00, 0.20, 0.10, 0.70], 0.30),
    "Seguridad y cumplimiento": (2,  0.40, [0.10, 0.40, 0.40, 0.10, 0.00], 0.40),
    "Onboarding":               (3,  0.00, [0.00, 0.20, 0.70, 0.10, 0.00], 0.52),
    "Offboarding":              (3,  0.00, [0.00, 0.15, 0.75, 0.10, 0.00], 0.62),
}
PRIORITIES = ["Critica", "Alta", "Media", "Baja", "Planeacion"]
SLA_HOURS = {"Critica": 4, "Alta": 8, "Media": 24, "Baja": 48, "Planeacion": 120}
SIGMA = 0.6  # dispersión lognormal del tiempo de resolución

AREAS = {"Auditoría": 0.30, "Consultoría": 0.22, "Impuestos": 0.18, "Legal": 0.08,
         "Finanzas": 0.08, "Talento Humano": 0.06, "Comercial": 0.05, "Tecnología": 0.03}
N_USERS = 620
CHANNELS = {"Selfservice": 0.78, "Correo electronico": 0.16, "Teams": 0.06}

# ---- PATRONES SEMBRADOS -------------------------------------------------------
# 1) Rotación: Agente 03 sale el 2025-03-14 y no se reemplaza hasta el 2025-09-01
#    (entra Agente 06). Con un agente menos, la carga sube y el SLA cae.
AGENT_PERIODS = {
    "Agente 01": (START, END), "Agente 02": (START, END),
    "Agente 03": (START, pd.Timestamp("2025-03-14 18:00")),
    "Agente 04": (START, END),
    "Agente 06": (pd.Timestamp("2025-09-01"), END),
}
N2_AGENT = "Agente 05"   # Infraestructura N2: Red y VPN, Seguridad, Mantenimiento
N2_CATEGORIES = {"Red y VPN", "Seguridad y cumplimiento", "Mantenimiento programado"}
ORPHANS = 3              # tickets de Agente 03 que quedan abiertos al salir
# 2) Caídas del proveedor de correo en la nube: picos de tickets críticos que esperan
#    al proveedor (causa externa) y casi siempre vencen el SLA.
VENDOR_OUTAGES = [("2024-05-21 08:40", 18, 7.0), ("2024-11-06 10:15", 14, 5.5),
                  ("2025-06-17 09:05", 20, 9.0)]  # (inicio, tickets, horas de caída)
# 3) Offboarding: proceso de varios pasos con el SLA genérico de un requerimiento
#    (factor de esfuerzo alto en CATEGORIES) -> peor cumplimiento.
# 4) Cambios de configuración de correo que esperan aprobación de Seguridad.
SECURITY_WAIT_SHARE = 0.15


def _agent_load(ts: pd.Timestamp) -> tuple[list[str], float]:
    active = [a for a, (s, e) in AGENT_PERIODS.items() if s <= ts <= e]
    return active, 4 / len(active)   # 4 agentes N1 = carga normal


def generate(seed: int = 2024) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    cats = list(CATEGORIES)
    cat_w = np.array([CATEGORIES[c][0] for c in cats], float)
    cat_w /= cat_w.sum()
    users = [f"Usuario {i:03d}" for i in range(1, N_USERS + 1)]
    user_w = rng.pareto(1.6, N_USERS) + 1
    user_w /= user_w.sum()
    user_area = dict(zip(users, rng.choice(list(AREAS), N_USERS, p=list(AREAS.values()))))
    hours, hour_w = np.array(list(HOUR_WEIGHTS)), np.array(list(HOUR_WEIGHTS.values()), float)
    hour_w /= hour_w.sum()

    rows = []
    for day in pd.date_range(START.normalize(), END.normalize(), freq="D"):
        lam = BASE_TICKETS_PER_WORKDAY * MONTH_FACTOR[day.month] * WEEKDAY_FACTOR[day.dayofweek]
        for _ in range(rng.poisson(lam)):
            ts = day + pd.Timedelta(hours=int(rng.choice(hours, p=hour_w)),
                                    minutes=int(rng.integers(0, 60)))
            cat = str(rng.choice(cats, p=cat_w))
            _, inc_share, prio_mix, effort = CATEGORIES[cat]
            rows.append(dict(ts=ts, cat=cat,
                             tipo="INC" if rng.random() < inc_share else "REQ",
                             prio=str(rng.choice(PRIORITIES, p=prio_mix)),
                             effort=effort, externa=False, wait_h=0.0))
    # Ingresos y retiros extra en temporadas de contratación (enero y julio).
    for year in (2024, 2025):
        for month, cat, n in ((1, "Onboarding", 25), (7, "Onboarding", 18), (6, "Offboarding", 14),
                              (12, "Offboarding", 16)):
            for _ in range(n):
                day = pd.Timestamp(year, month, int(rng.integers(1, 28)))
                if day.dayofweek >= 5:
                    day -= pd.Timedelta(days=2)
                ts = day + pd.Timedelta(hours=int(rng.choice(hours, p=hour_w)),
                                        minutes=int(rng.integers(0, 60)))
                rows.append(dict(ts=ts, cat=cat, tipo="REQ",
                                 prio=str(rng.choice(PRIORITIES, p=CATEGORIES[cat][2])),
                                 effort=CATEGORIES[cat][3], externa=False, wait_h=0.0))
    for start, n, dur in VENDOR_OUTAGES:
        t0 = pd.Timestamp(start)
        for _ in range(n):
            ts = t0 + pd.Timedelta(minutes=float(rng.exponential(dur * 60 / 3)))
            remaining = max(0.0, dur - (ts - t0).total_seconds() / 3600)
            rows.append(dict(ts=ts.floor("min"), cat="Correo y buzones", tipo="INC",
                             prio="Critica" if rng.random() < 0.85 else "Alta",
                             effort=0.15, externa=True, wait_h=remaining + rng.uniform(0.3, 1.5)))

    df = pd.DataFrame(rows).sort_values("ts").reset_index(drop=True)

    out = []
    for r in df.itertuples():
        window = SLA_HOURS[r.prio]
        if r.cat in N2_CATEGORIES and rng.random() < 0.7:
            agent, load = N2_AGENT, 1.0
        else:
            active, load = _agent_load(r.ts)
            agent = str(rng.choice(active))
        wait = r.wait_h
        externa = r.externa
        if r.cat == "Correo y buzones" and not externa and r.tipo == "REQ" \
                and rng.random() < SECURITY_WAIT_SHARE:
            wait = float(rng.uniform(4, 30))   # espera aprobación de Seguridad/Infra
            externa = True
        # La carga extra pesa más en los tickets con ventanas cortas.
        load_penalty = load ** (1.5 if window <= 8 else 1.2)
        hours_to_solve = window * r.effort * load_penalty * rng.lognormal(0, SIGMA) + wait
        due = r.ts + pd.Timedelta(hours=window)
        solved = r.ts + pd.Timedelta(hours=float(hours_to_solve))
        if solved > END:
            solved = END
        estado = "Cerrada / Anulada" if rng.random() < 0.006 else "Cerrada / Solucionado"
        out.append({
            "Código nuevo": 0,
            "Fecha radicación": r.ts,
            "Fecha de vencimiento": due,
            "Fecha solución": solved,
            "Vencimiento": "Vencida" if solved > due else "No Vencida",
            "Estado": estado,
            "Prioridad": r.prio,
            "Grupo": "Infraestructura N2" if agent == N2_AGENT else "Mesa N1",
            "Responsable": agent,
            "Vía": str(rng.choice(list(CHANNELS), p=list(CHANNELS.values()))),
            "Usuario": None,
            "Tipo": r.tipo,
            "Categoria": r.cat,
            "Causa externa": "Sí" if externa else "No",
        })
    res = pd.DataFrame(out)
    res["Usuario"] = rng.choice(users, len(res), p=user_w)
    res["Área"] = res["Usuario"].map(user_area)

    # Tickets huérfanos: los últimos asignados a Agente 03 quedan abiertos al salir.
    idx = res[(res["Responsable"] == "Agente 03")].sort_values("Fecha radicación").index[-ORPHANS:]
    res.loc[idx, ["Estado", "Vencimiento"]] = ["Abierta / Aceptada", "Vencida"]
    res.loc[idx, "Fecha solución"] = pd.NaT
    # Tickets que siguen abiertos al cierre del periodo (aún dentro del plazo o no).
    tail = res["Fecha radicación"] > END - pd.Timedelta(days=2)
    res.loc[tail & (res["Fecha solución"] >= END), ["Estado", "Fecha solución"]] = ["Abierta / Aceptada", pd.NaT]

    res = res.sort_values("Fecha radicación").reset_index(drop=True)
    res["Código nuevo"] = np.arange(10001, 10001 + len(res))
    for col in ("Fecha radicación", "Fecha de vencimiento", "Fecha solución"):
        res[col] = res[col].dt.strftime(DATE_FMT)
    return res[["Código nuevo", "Fecha radicación", "Fecha de vencimiento", "Fecha solución",
                "Vencimiento", "Estado", "Prioridad", "Grupo", "Responsable", "Vía",
                "Usuario", "Área", "Tipo", "Categoria", "Causa externa"]]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=2024)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    df = generate(args.seed)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.out, index=False, encoding="utf-8")
    print(f"{len(df)} tickets sintéticos -> {args.out}")


if __name__ == "__main__":
    main()
