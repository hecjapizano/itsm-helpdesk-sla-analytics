"""Dashboard interactivo ITSM Helpdesk Analytics usando Streamlit y Plotly."""

from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from metrics import (
    PRIORITY_ORDER,
    compute_kpis,
    demand_heatmap,
    monthly_trend,
    pareto_categories,
    sla_by_dimension,
)

# Configuración
st.set_page_config(
    page_title="ITSM Helpdesk Analytics",
    page_icon="📊",
    layout="wide",
)

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "processed" / "tickets_clean.parquet"
SLA_TARGET = 90.0


@st.cache_data
def load_data():
    """Carga datos del parquet y asegura tipos datetime correctos."""
    df = pd.read_parquet(DATA_PATH)
    df["fecha_radicacion"] = pd.to_datetime(df["fecha_radicacion"])
    df["fecha_vencimiento"] = pd.to_datetime(df["fecha_vencimiento"])
    return df


def main():
    """Función principal del dashboard."""
    st.title("📊 ITSM Helpdesk Analytics Dashboard")

    # Validar existencia del archivo de datos
    if not DATA_PATH.exists():
        st.error(f"Archivo de datos no encontrado en: {DATA_PATH}")
        st.stop()

    # Cargar datos
    df = load_data()

    # ===== BARRA LATERAL CON FILTROS =====
    st.sidebar.header("🔍 Filtros")

    # Filtro de rango de fechas
    date_range = st.sidebar.date_input(
        "Rango de fechas de radicación",
        value=(df["fecha_radicacion"].min().date(), df["fecha_radicacion"].max().date()),
        min_value=df["fecha_radicacion"].min().date(),
        max_value=df["fecha_radicacion"].max().date(),
    )

    # Manejar tupla de 1 o 2 elementos
    if isinstance(date_range, tuple):
        if len(date_range) == 1:
            fecha_inicio = fecha_fin = pd.Timestamp(date_range[0])
        else:
            fecha_inicio = pd.Timestamp(date_range[0])
            fecha_fin = pd.Timestamp(date_range[1])
    else:
        fecha_inicio = fecha_fin = pd.Timestamp(date_range)

    # Filtro de prioridad (ordenado)
    prioridades_disponibles = sorted(
        df["prioridad"].unique(),
        key=lambda x: PRIORITY_ORDER.index(x) if x in PRIORITY_ORDER else len(PRIORITY_ORDER),
    )
    prioridades_seleccionadas = st.sidebar.multiselect(
        "Prioridad",
        options=prioridades_disponibles,
        default=prioridades_disponibles,
    )

    # Filtro de categoría
    categorias = sorted(df["categoria"].unique())
    categorias_seleccionadas = st.sidebar.multiselect(
        "Categoría",
        options=categorias,
        default=categorias,
    )

    # Filtro de canal
    canales = sorted(df["canal"].unique())
    canales_seleccionados = st.sidebar.multiselect(
        "Canal",
        options=canales,
        default=canales,
    )

    # Aplicar filtros
    filtered_df = df[
        (df["fecha_radicacion"].dt.date >= fecha_inicio.date())
        & (df["fecha_radicacion"].dt.date <= fecha_fin.date())
        & (df["prioridad"].isin(prioridades_seleccionadas))
        & (df["categoria"].isin(categorias_seleccionadas))
        & (df["canal"].isin(canales_seleccionados))
    ].reset_index(drop=True)

    # Validar si el DataFrame filtrado está vacío
    if filtered_df.empty:
        st.warning("No hay datos que coincidan con los filtros seleccionados.")
        st.stop()

    # ===== FILA SUPERIOR CON KPIs =====
    kpis = compute_kpis(filtered_df)

    col1, col2, col3, col4, col5 = st.columns(5)

    with col1:
        st.metric(
            label="📋 Total Tickets",
            value=f"{kpis['total']:,}",
        )

    with col2:
        st.metric(
            label="✅ Cumplimiento SLA",
            value=f"{kpis['sla_pct']:.2f}%",
            delta=(
                f"{kpis['sla_pct'] - SLA_TARGET:+.2f} pp "
                f"vs {SLA_TARGET:.0f}%"
            ),
            delta_color="inverse",
        )

    with col3:
        st.metric(
            label="❌ Cerrados Fuera de SLA",
            value=kpis["fuera_sla"],
        )

    with col4:
        st.metric(
            label="📦 Backlog Activo",
            value=kpis["backlog"],
        )

    with col5:
        st.metric(
            label="👥 Solicitantes Únicos",
            value=kpis["solicitantes_unicos"],
        )

    # ===== PESTAÑAS =====
    tab1, tab2, tab3 = st.tabs(
        ["📈 Resumen Ejecutivo", "🎯 Demanda y Pareto", "⚠️ Riesgo y SLA"]
    )

    # ===== TAB 1: RESUMEN EJECUTIVO =====
    with tab1:
        st.subheader("Tendencia Mensual de Volumen y SLA")

        # Gráfico combinado: barras de total + línea de SLA + línea punteada de objetivo
        monthly_data = monthly_trend(filtered_df)

        if not monthly_data.empty:
            fig_monthly = make_subplots(
                specs=[[{"secondary_y": True}]],
                subplot_titles=("",),
            )

            # Barras de volumen total
            fig_monthly.add_trace(
                go.Bar(
                    x=monthly_data["anio_mes"],
                    y=monthly_data["total"],
                    name="Total Tickets",
                    marker=dict(color="steelblue"),
                    yaxis="y",
                ),
                secondary_y=False,
            )

            # Línea de cumplimiento SLA
            fig_monthly.add_trace(
                go.Scatter(
                    x=monthly_data["anio_mes"],
                    y=monthly_data["sla_pct"],
                    name="Cumplimiento SLA (%)",
                    mode="lines+markers+text",
                    line=dict(color="#34D399", width=3),
                    texttemplate="%{y:.1f}%",
                    textposition="top center",
                    yaxis="y2",
                ),
                secondary_y=True,
            )

            # Línea punteada del objetivo SLA
            fig_monthly.add_hline(
                y=SLA_TARGET,
                line_dash="dash",
                line_color="red",
                name=f"Objetivo SLA ({SLA_TARGET}%)",
                secondary_y=True,
            )

            fig_monthly.update_xaxes(title_text="Mes")
            fig_monthly.update_yaxes(title_text="Cantidad de Tickets", secondary_y=False)
            fig_monthly.update_yaxes(
                title_text="Cumplimiento SLA (%)",
                range=[60, 108],
                dtick=10,
                secondary_y=True,
            )
            fig_monthly.update_layout(hovermode="x unified", height=400)

            st.plotly_chart(fig_monthly, width="stretch")
        else:
            st.info("No hay datos disponibles para la tendencia mensual.")

        # Dos columnas: SLA por prioridad y tabla de desempeño por canal
        col_left, col_right = st.columns(2)

        with col_left:
            st.subheader("Cumplimiento SLA por Prioridad")
            sla_prioridad = sla_by_dimension(filtered_df, "prioridad")

            if not sla_prioridad.empty:
                fig_prioridad = px.bar(
                    sla_prioridad,
                    x="sla_pct",
                    y="prioridad",
                    orientation="h",
                    title="",
                    labels={"sla_pct": "SLA (%)", "prioridad": ""},
                    color="sla_pct",
                    color_continuous_scale="RdYlGn",
                    color_continuous_midpoint=SLA_TARGET,
                )
                fig_prioridad.update_traces(
                    texttemplate="%{x:.1f}%",
                    textposition="outside",
                )
                fig_prioridad.update_layout(
                    height=300,
                    showlegend=False,
                    coloraxis_showscale=False,
                )
                st.plotly_chart(fig_prioridad, width="stretch")
            else:
                st.info("No hay datos de SLA por prioridad.")

        with col_right:
            st.subheader("Desempeño por Canal")
            sla_canal = sla_by_dimension(filtered_df, "canal")

            if not sla_canal.empty:
                st.dataframe(
                    sla_canal.rename(
                        columns={
                            "canal": "Canal",
                            "cerrados": "Cerrados",
                            "sla_ok": "Cumplidos",
                            "fuera_sla": "Vencidos",
                            "sla_pct": "Cumplimiento %",
                            "pct_vencimientos": "% Vencimientos",
                        }
                    ),
                    width="stretch",
                    hide_index=True,
                )
            else:
                st.info("No hay datos de desempeño por canal.")

    # ===== TAB 2: DEMANDA Y PARETO =====
    with tab2:
        st.subheader("Análisis Pareto de Categorías")

        # Gráfico Pareto: barras de tickets + línea de porcentaje acumulado + línea en 80%
        pareto_data = pareto_categories(filtered_df)

        if not pareto_data.empty:
            fig_pareto = make_subplots(
                specs=[[{"secondary_y": True}]],
                subplot_titles=("",),
            )

            # Barras de cantidad de tickets
            fig_pareto.add_trace(
                go.Bar(
                    x=pareto_data["categoria"],
                    y=pareto_data["count"],
                    name="Tickets",
                    marker=dict(color="steelblue"),
                    text=pareto_data["count"],
                    texttemplate="%{text}",
                    textposition="outside",
                    yaxis="y",
                ),
                secondary_y=False,
            )

            # Línea de porcentaje acumulado
            fig_pareto.add_trace(
                go.Scatter(
                    x=pareto_data["categoria"],
                    y=pareto_data["pct_acumulado"],
                    name="% Acumulado",
                    line=dict(color="orange", width=3),
                    yaxis="y2",
                ),
                secondary_y=True,
            )

            # Línea en 80%
            fig_pareto.add_hline(
                y=80,
                line_dash="dash",
                line_color="green",
                name="Regla 80/20",
                secondary_y=True,
            )

            fig_pareto.update_xaxes(title_text="Categoría")
            fig_pareto.update_yaxes(title_text="Cantidad de Tickets", secondary_y=False)
            fig_pareto.update_yaxes(
                title_text="% Acumulado",
                range=[0, 108],
                dtick=20,
                secondary_y=True,
            )
            fig_pareto.update_layout(hovermode="x unified", height=400)

            st.plotly_chart(fig_pareto, width="stretch")
        else:
            st.info("No hay datos disponibles para el análisis Pareto.")

        # Heatmap de demanda por día y hora
        st.subheader("Demanda por Día y Hora")
        heatmap_data = demand_heatmap(filtered_df)

        if not heatmap_data.empty:
            fig_heatmap = px.imshow(
                heatmap_data,
                labels=dict(x="Hora del Día", y="Día de la Semana", color="Tickets"),
                title="",
                color_continuous_scale="YlOrRd",
                text_auto=True,
            )
            fig_heatmap.update_layout(height=300)
            st.plotly_chart(fig_heatmap, width="stretch")
        else:
            st.info("No hay datos de demanda disponibles.")

    # ===== TAB 3: RIESGO Y SLA =====
    with tab3:
        # Dos columnas: SLA por categoría
        col_left, col_right = st.columns(2)

        with col_left:
            st.subheader("Cumplimiento SLA por Categoría")
            sla_categoria = sla_by_dimension(filtered_df, "categoria")

            if not sla_categoria.empty:
                # Ordenar de menor a mayor SLA
                sla_categoria_sorted = sla_categoria.sort_values("sla_pct")

                fig_categoria_sla = px.bar(
                    sla_categoria_sorted,
                    x="sla_pct",
                    y="categoria",
                    orientation="h",
                    title="",
                    labels={"sla_pct": "Cumplimiento SLA (%)", "categoria": ""},
                    color="sla_pct",
                    color_continuous_scale="RdYlGn",
                    color_continuous_midpoint=SLA_TARGET,
                )
                fig_categoria_sla.update_traces(
                    texttemplate="%{x:.1f}%",
                    textposition="outside",
                )
                fig_categoria_sla.update_layout(
                    height=400,
                    showlegend=False,
                    coloraxis_showscale=False,
                )
                st.plotly_chart(fig_categoria_sla, width="stretch")
            else:
                st.info("No hay datos de SLA por categoría.")

        with col_right:
            st.subheader("Tickets Vencidos por Categoría")
            sla_categoria = sla_by_dimension(filtered_df, "categoria")

            if not sla_categoria.empty:
                # Ordenar por cantidad de vencidos
                sla_categoria_vencidos = sla_categoria.sort_values("fuera_sla")

                fig_categoria_vencidos = px.bar(
                    sla_categoria_vencidos,
                    x="fuera_sla",
                    y="categoria",
                    orientation="h",
                    title="",
                    labels={"fuera_sla": "Tickets Fuera de SLA", "categoria": ""},
                    color="pct_vencimientos",
                    color_continuous_scale="Reds",
                    hover_data={"pct_vencimientos": ":.2f"},
                    custom_data=["pct_vencimientos"],
                )
                fig_categoria_vencidos.update_traces(
                    texttemplate="%{x:.0f} (%{customdata[0]:.1f}%)",
                    textposition="outside",
                )
                fig_categoria_vencidos.update_layout(
                    height=400,
                    coloraxis_showscale=False,
                )
                st.plotly_chart(fig_categoria_vencidos, width="stretch")
            else:
                st.info("No hay datos de tickets vencidos por categoría.")

        # Boxplot de ventana SLA por prioridad (percentil 95)
        st.subheader("Distribución de Ventana SLA por Prioridad (Percentil 95)")

        # Calcular percentil 95 por prioridad
        p95 = filtered_df.groupby("prioridad")["ventana_sla_horas"].quantile(0.95).max()
        filtered_p95 = filtered_df[filtered_df["ventana_sla_horas"] <= p95]

        if not filtered_p95.empty:
            fig_boxplot = px.box(
                filtered_p95,
                x="prioridad",
                y="ventana_sla_horas",
                title="",
                labels={
                    "ventana_sla_horas": "Ventana SLA (horas)",
                    "prioridad": "Prioridad",
                },
                color="prioridad",
                category_orders={"prioridad": PRIORITY_ORDER},
            )
            fig_boxplot.update_layout(height=400, showlegend=False)
            st.plotly_chart(fig_boxplot, width="stretch")
        else:
            st.info("No hay datos de ventana SLA disponibles.")


if __name__ == "__main__":
    main()
