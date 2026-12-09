"""Métricas agregadas para el análisis de tickets de la mesa de ayuda."""

import pandas as pd


DAY_ORDER = [
    "Lunes",
    "Martes",
    "Miércoles",
    "Jueves",
    "Viernes",
    "Sábado",
    "Domingo",
]
PRIORITY_ORDER = ["Critica", "Alta", "Media", "Baja", "Planeacion"]


def _validate_columns(df: pd.DataFrame, columns: set[str]) -> None:
    if not isinstance(df, pd.DataFrame):
        raise TypeError("df debe ser un pandas.DataFrame")
    missing = sorted(columns - set(df.columns))
    if missing:
        raise ValueError(f"Faltan columnas requeridas: {', '.join(missing)}")


def compute_kpis(df: pd.DataFrame) -> dict[str, float | int]:
    """Calcula los KPIs principales para un conjunto de tickets."""
    required = {
        "ticket_id",
        "esta_cerrado",
        "cumplio_sla",
        "solicitante_id",
        "es_horario_laboral",
    }
    _validate_columns(df, required)

    total = len(df)
    cerrados = int(df["esta_cerrado"].fillna(False).astype(bool).sum())
    sla = df["cumplio_sla"].dropna().astype(bool)
    sla_ok = int(sla.sum())

    return {
        "total": total,
        "cerrados": cerrados,
        "backlog": total - cerrados,
        "sla_pct": round(sla_ok / len(sla) * 100, 2) if len(sla) else 0.0,
        "fuera_sla": len(sla) - sla_ok,
        "solicitantes_unicos": int(df["solicitante_id"].nunique()),
        "horario_laboral_pct": (
            round(float(df["es_horario_laboral"].astype(float).mean()) * 100, 2)
            if total
            else 0.0
        ),
    }


def monthly_trend(df: pd.DataFrame) -> pd.DataFrame:
    """Resume volumen y SLA por mes en orden cronológico."""
    required = {"ticket_id", "anio_mes", "esta_cerrado", "cumplio_sla"}
    _validate_columns(df, required)
    columns = ["anio_mes", "total", "cerrados", "sla_ok", "fuera_sla", "sla_pct"]
    if df.empty:
        return pd.DataFrame(columns=columns)

    grouped = df.groupby("anio_mes", observed=True).agg(
        total=("ticket_id", "size"),
        cerrados=("esta_cerrado", "sum"),
        sla_ok=("cumplio_sla", lambda values: values.fillna(False).sum()),
        fuera_sla=(
            "cumplio_sla",
            lambda values: values.eq(False).fillna(False).sum(),
        ),
    )
    evaluated = grouped["sla_ok"] + grouped["fuera_sla"]
    # Un mes sin tickets evaluados no tiene cumplimiento: queda NaN, no 0 %.
    grouped["sla_pct"] = (
        grouped["sla_ok"].astype(float).div(evaluated.astype(float).where(evaluated > 0)).mul(100)
    )
    return grouped.reset_index().sort_values("anio_mes")[columns].reset_index(
        drop=True
    )


def pareto_categories(df: pd.DataFrame) -> pd.DataFrame:
    """Calcula el conteo y porcentaje acumulado por categoría."""
    _validate_columns(df, {"ticket_id", "categoria"})
    columns = ["categoria", "count", "pct", "pct_acumulado"]
    if df.empty:
        return pd.DataFrame(columns=columns)

    grouped = (
        df.groupby("categoria", observed=True)
        .agg(count=("ticket_id", "size"))
        .sort_values("count", ascending=False)
    )
    grouped["pct"] = grouped["count"].div(grouped["count"].sum()).mul(100)
    grouped["pct_acumulado"] = grouped["pct"].cumsum()
    return grouped.reset_index()[columns]


def sla_by_dimension(df: pd.DataFrame, column: str) -> pd.DataFrame:
    """Calcula el cumplimiento SLA de los tickets cerrados por dimensión."""
    _validate_columns(df, {"esta_cerrado", "cumplio_sla", column})
    columns = [
        column,
        "cerrados",
        "sla_ok",
        "fuera_sla",
        "sla_pct",
        "pct_vencimientos",
    ]
    closed = df[df["esta_cerrado"].fillna(False).astype(bool)]
    if closed.empty:
        return pd.DataFrame(columns=columns)

    grouped = closed.groupby(column, observed=True).agg(
        cerrados=("esta_cerrado", "size"),
        sla_ok=("cumplio_sla", lambda values: values.fillna(False).sum()),
        fuera_sla=(
            "cumplio_sla",
            lambda values: values.eq(False).fillna(False).sum(),
        ),
    )
    evaluated = grouped["sla_ok"] + grouped["fuera_sla"]
    grouped["sla_pct"] = (
        grouped["sla_ok"].div(evaluated.replace(0, pd.NA)).mul(100).fillna(0.0)
    ).round(2)
    total_fuera_sla = grouped["fuera_sla"].sum()
    if total_fuera_sla == 0:
        grouped["pct_vencimientos"] = 0.0
    else:
        grouped["pct_vencimientos"] = (
            grouped["fuera_sla"].div(total_fuera_sla).mul(100).round(2)
        )
    grouped = grouped.reset_index()

    if column == "prioridad":
        grouped[column] = pd.Categorical(
            grouped[column], categories=PRIORITY_ORDER, ordered=True
        )
        grouped = grouped.sort_values(column)
    else:
        grouped = grouped.sort_values("cerrados", ascending=False)
    return grouped[columns].reset_index(drop=True)


def demand_heatmap(df: pd.DataFrame) -> pd.DataFrame:
    """Cuenta tickets por día y hora, incluyendo días y horas sin demanda."""
    _validate_columns(df, {"ticket_id", "dia_semana", "hora"})
    if df.empty:
        return pd.DataFrame(0, index=DAY_ORDER, columns=range(24))

    pivot = df.pivot_table(
        index="dia_semana",
        columns="hora",
        values="ticket_id",
        aggfunc="count",
        fill_value=0,
    )
    return pivot.reindex(index=DAY_ORDER, columns=range(24), fill_value=0)
