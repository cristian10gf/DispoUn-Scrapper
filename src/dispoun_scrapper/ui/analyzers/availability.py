"""
Analizador de disponibilidad de salones.

Replica la lógica del backend para calcular disponibilidad
de salones en rangos de tiempo específicos.
"""

from datetime import time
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


class AvailabilityAnalyzer:
    """Analiza disponibilidad de salones basado en horarios ocupados."""

    HORA_INICIO_DIA = time(6, 30)
    HORA_FIN_DIA = time(22, 0)

    def __init__(self, data: ScrapperData):
        self.data = data
        self.df = data.df

    def get_salon_schedule(self, salon: str, dia: str | None = None) -> pd.DataFrame:
        mask = self.df["nombre_salon"] == salon
        if dia:
            mask &= self.df["dia"] == dia

        result = self.df[mask][
            [
                "nombre_materia",
                "profesor",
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

    def get_available_slots(
        self,
        salon: str,
        dia: str,
        hora_inicio: time | None = None,
        hora_fin: time | None = None,
    ) -> list[dict[str, Any]]:
        hora_inicio = hora_inicio or self.HORA_INICIO_DIA
        hora_fin = hora_fin or self.HORA_FIN_DIA

        schedule = self.get_salon_schedule(salon, dia)
        if schedule.empty:
            return [
                {
                    "inicio": hora_inicio.strftime("%H:%M"),
                    "fin": hora_fin.strftime("%H:%M"),
                    "duracion_minutos": self._time_diff_minutes(hora_inicio, hora_fin),
                }
            ]

        occupied_slots = []
        for _, row in schedule.iterrows():
            try:
                h_inicio = self._parse_time(row["hora_inicio"])
                h_fin = self._parse_time(row["hora_fin"])
                if h_inicio and h_fin:
                    occupied_slots.append((h_inicio, h_fin))
            except Exception:
                continue

        occupied_slots.sort(key=lambda x: x[0])

        available = []
        current_start = hora_inicio
        for occ_start, occ_end in occupied_slots:
            if current_start < occ_start:
                available.append(
                    {
                        "inicio": current_start.strftime("%H:%M"),
                        "fin": occ_start.strftime("%H:%M"),
                        "duracion_minutos": self._time_diff_minutes(current_start, occ_start),
                    }
                )
            current_start = max(current_start, occ_end)

        if current_start < hora_fin:
            available.append(
                {
                    "inicio": current_start.strftime("%H:%M"),
                    "fin": hora_fin.strftime("%H:%M"),
                    "duracion_minutos": self._time_diff_minutes(current_start, hora_fin),
                }
            )

        return available

    def get_disponibility_summary(self, bloque: str | None = None, dia: str | None = None) -> pd.DataFrame:
        df_filtered = self.df.copy()
        if bloque:
            df_filtered = df_filtered[df_filtered["nombre_bloque"] == bloque]
        if dia:
            df_filtered = df_filtered[df_filtered["dia"] == dia]

        salones_info = []
        salones = df_filtered["nombre_salon"].unique()

        for salon in salones:
            salon_df = df_filtered[df_filtered["nombre_salon"] == salon]
            bloque_salon = salon_df["nombre_bloque"].iloc[0] if len(salon_df) > 0 else "N/A"

            total_horas_ocupadas = 0
            for _, row in salon_df.iterrows():
                try:
                    h_inicio = self._parse_time(row["hora_inicio"])
                    h_fin = self._parse_time(row["hora_fin"])
                    if h_inicio and h_fin:
                        total_horas_ocupadas += self._time_diff_minutes(h_inicio, h_fin) / 60
                except Exception:
                    continue

            horas_dia = 15.5
            dias_activos = salon_df["dia"].nunique() if not dia else 1
            horas_totales = horas_dia * dias_activos

            porcentaje_ocupacion = (
                (total_horas_ocupadas / horas_totales * 100) if horas_totales > 0 else 0
            )

            salones_info.append(
                {
                    "salon": salon,
                    "bloque": bloque_salon,
                    "clases": len(salon_df),
                    "horas_ocupadas": round(total_horas_ocupadas, 1),
                    "ocupacion_%": round(porcentaje_ocupacion, 1),
                }
            )

        result = pd.DataFrame(salones_info)
        if not result.empty:
            result = result.sort_values("ocupacion_%", ascending=False)
        return result

    def find_available_salons(
        self,
        dia: str,
        hora_inicio: time,
        hora_fin: time,
        bloque: str | None = None,
    ) -> list[dict[str, Any]]:
        df_filtered = self.df.copy()
        if bloque:
            df_filtered = df_filtered[df_filtered["nombre_bloque"] == bloque]

        all_salons = df_filtered[["nombre_salon", "nombre_bloque"]].drop_duplicates()
        available_salons = []

        for _, row in all_salons.iterrows():
            salon = row["nombre_salon"]
            salon_bloque = row["nombre_bloque"]

            salon_schedule = df_filtered[
                (df_filtered["nombre_salon"] == salon) & (df_filtered["dia"] == dia)
            ]

            is_available = True
            for _, sched in salon_schedule.iterrows():
                try:
                    sched_inicio = self._parse_time(sched["hora_inicio"])
                    sched_fin = self._parse_time(sched["hora_fin"])
                    if (
                        sched_inicio
                        and sched_fin
                        and not (hora_fin <= sched_inicio or hora_inicio >= sched_fin)
                    ):
                        is_available = False
                        break
                except Exception:
                    continue

            if is_available:
                available_salons.append(
                    {
                        "salon": salon,
                        "bloque": salon_bloque,
                        "disponible_desde": hora_inicio.strftime("%H:%M"),
                        "disponible_hasta": hora_fin.strftime("%H:%M"),
                    }
                )

        return sorted(available_salons, key=lambda x: (x["bloque"], x["salon"]))

    @staticmethod
    def _parse_time(value: Any) -> time | None:
        if pd.isna(value):
            return None
        if isinstance(value, time):
            return value
        if isinstance(value, str):
            try:
                parts = value.split(":")
                return time(int(parts[0]), int(parts[1]))
            except Exception:
                return None
        return None

    @staticmethod
    def _time_diff_minutes(t1: time, t2: time) -> int:
        return (t2.hour * 60 + t2.minute) - (t1.hour * 60 + t1.minute)
