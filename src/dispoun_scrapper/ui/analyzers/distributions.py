"""
Analizador de distribuciones y estadísticas.

Genera métricas y visualizaciones sobre la distribución
de clases, salones, bloques y horarios.
"""

import pandas as pd

from ..loaders import ScrapperData

DIAS_ORDER = {"L": 0, "M": 1, "X": 2, "J": 3, "V": 4, "S": 5, "D": 6}
DIAS_NOMBRES = {
    "L": "Lunes",
    "M": "Martes",
    "X": "Miércoles",
    "J": "Jueves",
    "V": "Viernes",
    "S": "Sábado",
    "D": "Domingo",
}


class DistributionAnalyzer:
    """Genera estadísticas y distribuciones de los datos."""

    def __init__(self, data: ScrapperData):
        self.data = data
        self.df = data.df

    def get_general_stats(self) -> dict:
        return {
            "total_horarios": len(self.df),
            "total_nrcs": self.df["nrc"].nunique(),
            "total_materias": self.df["nombre_materia"].nunique(),
            "total_profesores": self.df["profesor"].nunique(),
            "total_salones": self.df["nombre_salon"].nunique(),
            "total_bloques": self.df["nombre_bloque"].nunique(),
            "total_conjuntos": self.df["codigo_conjunto"].nunique(),
            "cupos_totales": self.df.groupby("nrc")["cupos"].first().sum(),
            "matriculados_totales": self.df.groupby("nrc")["matriculados"].first().sum(),
        }

    def get_distribution_by_bloque(self) -> pd.DataFrame:
        dist = (
            self.df.groupby("nombre_bloque")
            .agg(
                clases=("nrc", "count"),
                nrcs_unicos=("nrc", "nunique"),
                salones=("nombre_salon", "nunique"),
            )
            .reset_index()
        )
        return dist.sort_values("clases", ascending=False)

    def get_distribution_by_dia(self) -> pd.DataFrame:
        dist = (
            self.df.groupby("dia")
            .agg(
                clases=("nrc", "count"),
                nrcs_unicos=("nrc", "nunique"),
                profesores=("profesor", "nunique"),
            )
            .reset_index()
        )
        dist["dia_nombre"] = dist["dia"].map(DIAS_NOMBRES)
        dist["orden"] = dist["dia"].map(DIAS_ORDER)
        dist = dist.sort_values("orden").drop(columns=["orden"])
        return dist

    def get_distribution_by_hora(self) -> pd.DataFrame:
        df_temp = self.df.copy()
        df_temp["hora"] = df_temp["hora_inicio"].apply(
            lambda x: str(x).split(":")[0] if pd.notna(x) else "N/A"
        )
        dist = (
            df_temp.groupby("hora")
            .agg(clases=("nrc", "count"), salones_usados=("nombre_salon", "nunique"))
            .reset_index()
        )
        return dist.sort_values("hora")

    def get_distribution_by_conjunto(self) -> pd.DataFrame:
        dist = (
            self.df.groupby("codigo_conjunto")
            .agg(
                horarios=("nrc", "count"),
                materias=("nombre_materia", "nunique"),
                nrcs=("nrc", "nunique"),
                profesores=("profesor", "nunique"),
            )
            .reset_index()
        )
        return dist.sort_values("horarios", ascending=False)

    def get_distribution_by_modalidad(self) -> pd.DataFrame:
        if "modalidad" not in self.df.columns:
            return pd.DataFrame(columns=["modalidad", "clases"])

        dist = (
            self.df.groupby("modalidad")
            .agg(clases=("nrc", "count"), nrcs_unicos=("nrc", "nunique"))
            .reset_index()
        )
        return dist.sort_values("clases", ascending=False)

    def get_top_profesores(self, n: int = 10) -> pd.DataFrame:
        dist = (
            self.df.groupby("profesor")
            .agg(clases=("nrc", "count"), nrcs=("nrc", "nunique"), materias=("nombre_materia", "nunique"))
            .reset_index()
        )
        return dist.nlargest(n, "clases")

    def get_top_salones(self, n: int = 10) -> pd.DataFrame:
        dist = (
            self.df.groupby(["nombre_salon", "nombre_bloque"])
            .agg(clases=("nrc", "count"), materias=("nombre_materia", "nunique"), profesores=("profesor", "nunique"))
            .reset_index()
        )
        return dist.nlargest(n, "clases")

    def get_cupos_stats(self) -> pd.DataFrame:
        nrc_stats = (
            self.df.groupby(["codigo_conjunto", "nrc"])
            .agg(cupos=("cupos", "first"), matriculados=("matriculados", "first"))
            .reset_index()
        )

        stats = (
            nrc_stats.groupby("codigo_conjunto")
            .agg(
                total_nrcs=("nrc", "count"),
                cupos_totales=("cupos", "sum"),
                matriculados_totales=("matriculados", "sum"),
            )
            .reset_index()
        )

        stats["tasa_ocupacion_%"] = (
            stats["matriculados_totales"] / stats["cupos_totales"].replace(0, 1) * 100
        ).round(1)
        stats["cupos_disponibles"] = stats["cupos_totales"] - stats["matriculados_totales"]
        return stats.sort_values("cupos_totales", ascending=False)

    def get_heatmap_data(self) -> pd.DataFrame:
        df_temp = self.df.copy()
        df_temp["hora"] = df_temp["hora_inicio"].apply(
            lambda x: str(x).split(":")[0] if pd.notna(x) else None
        )
        df_temp = df_temp[df_temp["hora"].notna()]
        heatmap = df_temp.groupby(["dia", "hora"]).size().reset_index(name="clases")
        pivot = heatmap.pivot(index="hora", columns="dia", values="clases").fillna(0)
        dias_presentes = [d for d in DIAS_ORDER if d in pivot.columns]
        pivot = pivot[dias_presentes]
        return pivot.astype(int)

    def get_salones_by_bloque(self, bloque: str) -> pd.DataFrame:
        mask = self.df["nombre_bloque"] == bloque
        salones = (
            self.df[mask]
            .groupby("nombre_salon")
            .agg(clases=("nrc", "count"), materias=("nombre_materia", "nunique"))
            .reset_index()
        )
        return salones.sort_values("clases", ascending=False)
