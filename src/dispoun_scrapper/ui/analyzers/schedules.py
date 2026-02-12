"""
Analizador de horarios por profesor, materia y NRC.

Proporciona vistas detalladas de horarios semanales.
"""

from typing import Any

import pandas as pd

from ..loaders import ScrapperData

DIAS_NOMBRES = {
    "L": "Lunes",
    "M": "Martes",
    "X": "Miércoles",
    "J": "Jueves",
    "V": "Viernes",
    "S": "Sábado",
    "D": "Domingo",
}

DIAS_ORDER = {"L": 0, "M": 1, "X": 2, "J": 3, "V": 4, "S": 5, "D": 6}


class ScheduleAnalyzer:
    """Analiza horarios por diferentes criterios."""

    def __init__(self, data: ScrapperData):
        self.data = data
        self.df = data.df

    def get_profesor_schedule(self, profesor: str, include_partial_match: bool = True) -> pd.DataFrame:
        if include_partial_match:
            mask = self.df["profesor"].str.contains(profesor, case=False, na=False)
        else:
            mask = self.df["profesor"].str.lower() == profesor.lower()

        result = self.df[mask][
            [
                "profesor",
                "nombre_materia",
                "nombre_salon",
                "nombre_bloque",
                "dia",
                "hora_inicio",
                "hora_fin",
                "nrc",
                "grupo",
            ]
        ].copy()
        result["dia_order"] = result["dia"].map(DIAS_ORDER)
        result = result.sort_values(["dia_order", "hora_inicio"]).drop(columns=["dia_order"])
        return result

    def get_profesor_summary(self, profesor: str) -> dict[str, Any]:
        schedule = self.get_profesor_schedule(profesor)
        if schedule.empty:
            return {"profesor": profesor, "encontrado": False, "total_clases": 0}

        total_minutos = 0
        for _, row in schedule.iterrows():
            try:
                h_inicio = self._parse_time_str(row["hora_inicio"])
                h_fin = self._parse_time_str(row["hora_fin"])
                if h_inicio and h_fin:
                    minutos = (h_fin[0] * 60 + h_fin[1]) - (h_inicio[0] * 60 + h_inicio[1])
                    total_minutos += minutos
            except Exception:
                continue

        return {
            "profesor": profesor,
            "encontrado": True,
            "total_clases": len(schedule),
            "materias_unicas": schedule["nombre_materia"].nunique(),
            "nrcs": schedule["nrc"].nunique(),
            "salones_usados": schedule["nombre_salon"].nunique(),
            "dias_activos": schedule["dia"].nunique(),
            "horas_semanales": round(total_minutos / 60, 1),
        }

    def get_materia_schedule(self, nombre_materia: str, include_partial_match: bool = True) -> pd.DataFrame:
        if include_partial_match:
            mask = self.df["nombre_materia"].str.contains(nombre_materia, case=False, na=False)
        else:
            mask = self.df["nombre_materia"].str.lower() == nombre_materia.lower()

        result = self.df[mask][
            [
                "nombre_materia",
                "nrc",
                "grupo",
                "profesor",
                "nombre_salon",
                "nombre_bloque",
                "dia",
                "hora_inicio",
                "hora_fin",
                "cupos",
                "matriculados",
                "modalidad",
            ]
        ].copy()
        result["dia_order"] = result["dia"].map(DIAS_ORDER)
        result = result.sort_values(["nrc", "dia_order", "hora_inicio"]).drop(columns=["dia_order"])
        return result

    def get_materias_multiple(self, nombres_materias: list[str]) -> pd.DataFrame:
        all_schedules = []
        for nombre in nombres_materias:
            schedule = self.get_materia_schedule(nombre)
            if not schedule.empty:
                all_schedules.append(schedule)
        if not all_schedules:
            return pd.DataFrame()

        result = pd.concat(all_schedules, ignore_index=True)
        result["dia_order"] = result["dia"].map(DIAS_ORDER)
        result = result.sort_values(["nombre_materia", "nrc", "dia_order", "hora_inicio"]).drop(
            columns=["dia_order"]
        )
        return result

    def get_nrc_info(self, nrc: int) -> dict[str, Any]:
        nrc_df = self.df[self.df["nrc"] == nrc]
        if nrc_df.empty:
            return {"nrc": nrc, "encontrado": False}

        row = nrc_df.iloc[0]
        horarios = []
        for _, h in nrc_df.iterrows():
            horarios.append(
                {
                    "dia": DIAS_NOMBRES.get(h["dia"], h["dia"]),
                    "hora_inicio": h["hora_inicio"],
                    "hora_fin": h["hora_fin"],
                    "salon": h["nombre_salon"],
                    "bloque": h["nombre_bloque"],
                }
            )

        horarios = sorted(horarios, key=lambda x: DIAS_ORDER.get(x["dia"][:1], 99))

        return {
            "nrc": nrc,
            "encontrado": True,
            "nombre_materia": row["nombre_materia"],
            "codigo_conjunto": row.get("codigo_conjunto", "N/A"),
            "grupo": row["grupo"],
            "profesor": row["profesor"],
            "cupos": row["cupos"],
            "matriculados": row["matriculados"],
            "modalidad": row.get("modalidad", "N/A"),
            "departamento": row.get("departamento", "N/A"),
            "horarios": horarios,
        }

    def get_conjunto_materias(self, codigo_conjunto: str) -> pd.DataFrame:
        mask = self.df["codigo_conjunto"].str.upper() == codigo_conjunto.upper()
        result = self.df[mask][
            [
                "codigo_conjunto",
                "id_materia",
                "nombre_materia",
                "nrc",
                "grupo",
                "profesor",
                "nombre_salon",
                "dia",
                "hora_inicio",
                "hora_fin",
                "cupos",
                "matriculados",
            ]
        ].copy()

        result["dia_order"] = result["dia"].map(DIAS_ORDER)
        result = result.sort_values(["nombre_materia", "grupo", "dia_order", "hora_inicio"]).drop(
            columns=["dia_order"]
        )
        return result

    def get_conjunto_summary(self, codigo_conjunto: str) -> dict[str, Any]:
        df_conjunto = self.get_conjunto_materias(codigo_conjunto)
        if df_conjunto.empty:
            return {"codigo": codigo_conjunto, "encontrado": False}

        return {
            "codigo": codigo_conjunto,
            "encontrado": True,
            "total_materias": df_conjunto["nombre_materia"].nunique(),
            "total_nrcs": df_conjunto["nrc"].nunique(),
            "total_grupos": df_conjunto[["nombre_materia", "grupo"]].drop_duplicates().shape[0],
            "profesores_unicos": df_conjunto["profesor"].nunique(),
            "total_cupos": df_conjunto.groupby("nrc")["cupos"].first().sum(),
            "total_matriculados": df_conjunto.groupby("nrc")["matriculados"].first().sum(),
        }

    def search_by_name(self, query: str, search_in: str = "all") -> dict[str, pd.DataFrame]:
        results: dict[str, pd.DataFrame] = {}

        if search_in in ("all", "materias"):
            materias_mask = self.df["nombre_materia"].str.contains(query, case=False, na=False)
            if materias_mask.any():
                results["materias"] = self.df[materias_mask][
                    ["nombre_materia", "nrc", "profesor", "codigo_conjunto"]
                ].drop_duplicates()

        if search_in in ("all", "profesores"):
            prof_mask = self.df["profesor"].str.contains(query, case=False, na=False)
            if prof_mask.any():
                results["profesores"] = (
                    self.df[prof_mask][["profesor"]].drop_duplicates().reset_index(drop=True)
                )

        if search_in in ("all", "salones"):
            salon_mask = self.df["nombre_salon"].str.contains(query, case=False, na=False)
            if salon_mask.any():
                results["salones"] = self.df[salon_mask][
                    ["nombre_salon", "nombre_bloque"]
                ].drop_duplicates()

        return results

    @staticmethod
    def _parse_time_str(value: str) -> tuple[int, int] | None:
        try:
            parts = str(value).split(":")
            return (int(parts[0]), int(parts[1]))
        except Exception:
            return None
