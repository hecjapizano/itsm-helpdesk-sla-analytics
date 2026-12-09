from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_PUBLIC_PATH = PROJECT_ROOT / "data" / "raw" / "tickets_sinteticos.csv"
PROCESSED_PATH = PROJECT_ROOT / "data" / "processed" / "tickets_clean.parquet"

DATE_FORMAT = "%d/%m/%Y %H:%M"
# Fechas anteriores a este año se tratan como valores centinela de un ITSM, no como fechas reales.
MIN_VALID_YEAR = 2000

DAY_MAP = {
    0: "Lunes",
    1: "Martes",
    2: "Miércoles",
    3: "Jueves",
    4: "Viernes",
    5: "Sábado",
    6: "Domingo",
}

CHANNEL_MAP = {
    "Selfservice": "Portal Self-Service",
    "Correo electronico": "Correo Electrónico",
}

COLUMN_NAMES = {
    "Código nuevo": "ticket_id",
    "Usuario": "solicitante_id",
    "Tipo": "tipo",
    "Categoria": "categoria",
    "Vencimiento": "estado_vencimiento",
    "Prioridad": "prioridad",
    "Grupo": "grupo",
    "Responsable": "responsable_id",
    "Estado": "estado",
    "Fecha de vencimiento": "fecha_vencimiento",
    "Fecha radicación": "fecha_radicacion",
    "Fecha solución": "fecha_solucion",
    "Vía": "canal",
    "Área": "area",
    "Causa externa": "causa_externa",
}

REQUIRED_COLUMNS = {
    "ticket_id",
    "solicitante_id",
    "tipo",
    "categoria",
    "estado_vencimiento",
    "prioridad",
    "grupo",
    "responsable_id",
    "estado",
    "fecha_vencimiento",
    "fecha_radicacion",
    "canal",
    "fecha_solucion",
    "area",
    "causa_externa",
}


def validate_data(df: pd.DataFrame) -> None:
    """Valida el esquema y la consistencia básica de los tickets."""
    missing = sorted(REQUIRED_COLUMNS - set(df.columns))
    if missing:
        raise ValueError(f"Faltan columnas requeridas: {', '.join(missing)}")
    if df["ticket_id"].isna().any():
        raise ValueError("Existen ticket_id nulos")
    if not df["ticket_id"].is_unique:
        raise ValueError("ticket_id no es único")
    if df["fecha_radicacion"].isna().any():
        raise ValueError("Existen fechas de radicación nulas o inválidas")
    if (df["fecha_vencimiento"] < df["fecha_radicacion"]).any():
        raise ValueError(
            "Existen fechas de vencimiento menores a la fecha de radicación"
        )


def run_etl() -> pd.DataFrame:
    """Normaliza el CSV público y guarda el conjunto de datos procesado."""
    df = pd.read_csv(RAW_PUBLIC_PATH, encoding="utf-8-sig").rename(
        columns=COLUMN_NAMES
    )

    text_columns = df.select_dtypes(include=["object", "string"]).columns
    df[text_columns] = df[text_columns].apply(
        lambda column: column.astype("string").str.strip()
    )
    df["canal"] = df["canal"].replace(CHANNEL_MAP)

    df["fecha_radicacion"] = pd.to_datetime(
        df["fecha_radicacion"], format=DATE_FORMAT, errors="coerce"
    )
    df["fecha_vencimiento"] = pd.to_datetime(
        df["fecha_vencimiento"], format=DATE_FORMAT, errors="coerce"
    )
    df["fecha_solucion"] = pd.to_datetime(
        df["fecha_solucion"], format=DATE_FORMAT, errors="coerce"
    )
    df.loc[
        df["fecha_vencimiento"].dt.year < MIN_VALID_YEAR, "fecha_vencimiento"
    ] = pd.NaT
    validate_data(df)

    df["esta_cerrado"] = df["estado"].str.startswith("Cerrada")
    # SLA evaluable solo en tickets cerrados como solucionados con vencimiento válido.
    evaluable = (
        df["estado"].eq("Cerrada / Solucionado") & df["fecha_vencimiento"].notna()
    )
    df["cumplio_sla"] = (
        df["estado_vencimiento"]
        .map({"No Vencida": True, "Vencida": False})
        .astype("boolean")
        .where(evaluable, pd.NA)
    )
    df["ventana_sla_horas"] = (
        (df["fecha_vencimiento"] - df["fecha_radicacion"])
        .dt.total_seconds()
        .div(3600)
        .round(2)
    )
    df["horas_resolucion"] = (
        (df["fecha_solucion"] - df["fecha_radicacion"]).dt.total_seconds().div(3600).round(2)
    )
    df["anio_mes"] = df["fecha_radicacion"].dt.to_period("M").astype(str)
    df["dia_semana_num"] = df["fecha_radicacion"].dt.day_of_week
    df["dia_semana"] = df["dia_semana_num"].map(DAY_MAP)
    df["hora"] = df["fecha_radicacion"].dt.hour
    df["es_horario_laboral"] = (
        (df["dia_semana_num"] < 5) & df["hora"].between(8, 17)
    )

    df = df.sort_values("fecha_radicacion").reset_index(drop=True)
    PROCESSED_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(PROCESSED_PATH, index=False)

    print(f"ETL completado: {len(df)} filas procesadas")
    print(f"Vencimientos inválidos descartados: {df['fecha_vencimiento'].isna().sum()}")
    print("Conteo por categoría:")
    print(df["categoria"].value_counts().to_string())
    return df


if __name__ == "__main__":
    run_etl()
