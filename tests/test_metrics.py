import unittest

import pandas as pd

from src.etl import COLUMN_NAMES, REQUIRED_COLUMNS
from src.metrics import (
    compute_kpis,
    demand_heatmap,
    monthly_trend,
    pareto_categories,
    sla_by_dimension,
)


def make_tickets() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "ticket_id": ["T1", "T2", "T3", "T4"],
            "solicitante_id": ["S1", "S1", "S2", "S3"],
            "esta_cerrado": [True, True, True, False],
            "cumplio_sla": pd.Series(
                [True, False, True, pd.NA], dtype="boolean"
            ),
            "es_horario_laboral": [True, False, True, False],
            "anio_mes": ["2025-01", "2025-01", "2025-02", "2025-02"],
            "categoria": ["A", "A", "B", "B"],
            "prioridad": ["Alta", "Alta", "Baja", "Baja"],
            "dia_semana": ["Lunes", "Lunes", "Martes", "Domingo"],
            "hora": [8, 9, 10, 23],
        }
    )


class MetricsTests(unittest.TestCase):
    def test_compute_kpis_uses_only_evaluated_sla_tickets(self) -> None:
        kpis = compute_kpis(make_tickets())

        self.assertEqual(kpis["total"], 4)
        self.assertEqual(kpis["cerrados"], 3)
        self.assertEqual(kpis["backlog"], 1)
        self.assertEqual(kpis["fuera_sla"], 1)
        self.assertEqual(kpis["sla_pct"], 66.67)
        self.assertEqual(kpis["solicitantes_unicos"], 3)

    def test_compute_kpis_handles_empty_dataframe(self) -> None:
        kpis = compute_kpis(make_tickets().iloc[0:0])

        self.assertEqual(kpis["total"], 0)
        self.assertEqual(kpis["sla_pct"], 0.0)
        self.assertEqual(kpis["horario_laboral_pct"], 0.0)

    def test_monthly_trend_excludes_open_tickets_from_sla_denominator(
        self,
    ) -> None:
        result = monthly_trend(make_tickets()).set_index("anio_mes")

        self.assertEqual(result.loc["2025-01", "sla_pct"], 50.0)
        self.assertEqual(result.loc["2025-02", "sla_pct"], 100.0)

    def test_pareto_categories_sums_to_one_hundred_percent(self) -> None:
        result = pareto_categories(make_tickets())

        self.assertEqual(result["count"].sum(), 4)
        self.assertAlmostEqual(result["pct"].sum(), 100.0)
        self.assertAlmostEqual(result["pct_acumulado"].iloc[-1], 100.0)

    def test_sla_by_dimension_filters_open_tickets(self) -> None:
        result = sla_by_dimension(make_tickets(), "prioridad")

        self.assertEqual(result["cerrados"].sum(), 3)
        self.assertEqual(result["sla_pct"].iloc[0], 50.0)
        self.assertEqual(result["prioridad"].astype(str).tolist(), ["Alta", "Baja"])
        self.assertEqual(result["pct_vencimientos"].tolist(), [100.0, 0.0])

    def test_sla_by_dimension_handles_no_sla_breaches(self) -> None:
        tickets = make_tickets()
        tickets["cumplio_sla"] = pd.Series(
            [True, True, True, pd.NA], dtype="boolean"
        )

        result = sla_by_dimension(tickets, "prioridad")

        self.assertEqual(result["pct_vencimientos"].tolist(), [0.0, 0.0])
        self.assertTrue(result["sla_pct"].eq(100.0).all())

    def test_demand_heatmap_has_complete_week_and_day(self) -> None:
        result = demand_heatmap(make_tickets())

        self.assertEqual(result.shape, (7, 24))
        self.assertEqual(result.loc["Lunes", 8], 1)
        self.assertEqual(result.loc["Miércoles"].sum(), 0)

    def test_monthly_trend_month_without_evaluated_tickets_is_nan(self) -> None:
        df = make_tickets()
        df.loc[3, "anio_mes"] = "2025-03"   # solo un ticket abierto en marzo
        result = monthly_trend(df).set_index("anio_mes")

        self.assertEqual(result.loc["2025-03", "total"], 1)
        self.assertTrue(pd.isna(result.loc["2025-03", "sla_pct"]))

    def test_missing_column_fails_explicitly(self) -> None:
        with self.assertRaisesRegex(ValueError, "cumplio_sla"):
            compute_kpis(make_tickets().drop(columns="cumplio_sla"))

    def test_etl_maps_every_required_column(self) -> None:
        self.assertEqual(set(COLUMN_NAMES.values()), REQUIRED_COLUMNS)
        self.assertEqual(COLUMN_NAMES["Código nuevo"], "ticket_id")


if __name__ == "__main__":
    unittest.main()
