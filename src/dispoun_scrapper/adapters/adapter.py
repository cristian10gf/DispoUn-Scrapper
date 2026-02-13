from __future__ import annotations

import contextlib
import json
import logging
import time
from datetime import date, datetime
from datetime import time as time_type
from typing import Any

from ..core import (
    NIVELES,
    URL_MONITORIAS,
    URL_NRCINFO,
    V2_NRCINFO,
    get_nombre_periodo,
    getmateriasinfo,
    getMonitorias,
    getnrcinfo,
)
from .api_client import APIClient
from .config import ScrapperConfig
from .transformer import DataTransformer

logger = logging.getLogger(__name__)


def _serialize_json_value(obj: Any) -> Any:
    if isinstance(obj, (date, time_type)):
        return obj.isoformat()
    return obj


class ScrapperAdapter:
    def __init__(self, config: ScrapperConfig, *, progress=None):
        self.config = config
        self.progress = progress
        self.transformer = DataTransformer()
        self._inicio = datetime.now()
        self.stats: dict[str, Any] = {
            "total_nrcs_scrapeados": 0,
            "total_horarios_generados": 0,
            "total_enviados": 0,
            "total_errores": 0,
            "horarios_file": None,
            "inicio": self._inicio.isoformat(),
            "fin": None,
        }

        self.config.output_dir.mkdir(parents=True, exist_ok=True)

        self.client: APIClient | None = None
        if self.config.send_to_api:
            if not self.config.api_key:
                raise ValueError("api_key es requerida si send_to_api=True")
            self.client = APIClient(
                self.config.api_url,
                self.config.api_key,
                timeout=self.config.timeout,
                max_retries=self.config.max_retries,
            )

    def scrape_nrc_individual(self, nrc: int) -> dict[str, Any]:
        logger.info(f"Consultando NRC {nrc}...")

        try:
            nrc_data = getnrcinfo(
                str(nrc),
                URL_NRCINFO,
                datos_periodo=self.config.datos_periodo,
                datos_nivel=self.config.datos_nivel,
            )

            if nrc_data and nrc_data.get("nrc"):
                horarios = self.transformer.transform_nrc_horario(nrc_data)
                return {
                    "nrc": nrc_data.get("nrc"),
                    "nombre": nrc_data.get("name"),
                    "codigo": nrc_data.get("classcode"),
                    "profesores": nrc_data.get("teachers", []),
                    "cupos": nrc_data.get("quotas"),
                    "horarios": horarios,
                    "total_horarios": len(horarios),
                }

            return {"error": f"NRC {nrc} no encontrado"}
        except Exception as e:
            logger.error(f"Error consultando NRC {nrc}: {e}")
            return {"error": str(e)}

    def scrape_materias_por_codigo(self, codigos: list[str]) -> list[dict[str, Any]]:
        horarios_totales: list[dict[str, Any]] = []

        logger.info(f"Scrapeando {len(codigos)} códigos de materias...")
        if self.progress is not None:
            with contextlib.suppress(Exception):
                self.progress.codes_start(total_codigos=len(codigos))
        for idx, codigo in enumerate(codigos, 1):
            codigo_started = time.perf_counter()
            try:
                logger.info(f"[{idx}/{len(codigos)}] Scrapeando código: {codigo}")
                if self.progress is not None:
                    with contextlib.suppress(Exception):
                        self.progress.code_start(codigo=codigo, index=idx, total=len(codigos))

                materias_data = getmateriasinfo(
                    codigo,
                    V2_NRCINFO,
                    datos_periodo=self.config.datos_periodo,
                    datos_nivel=self.config.datos_nivel,
                )

                if self.progress is not None:
                    with contextlib.suppress(Exception):
                        self.progress.code_set_total_materias(
                            codigo=codigo,
                            total_materias=len(materias_data or []),
                        )

                if not materias_data:
                    logger.warning(f"Código {codigo}: sin datos")
                    if self.progress is not None:
                        with contextlib.suppress(Exception):
                            self.progress.code_done(
                                codigo=codigo,
                                index=idx,
                                total=len(codigos),
                                nrcs_total=int(self.stats.get("total_nrcs_scrapeados", 0)),
                                horarios_total=int(self.stats.get("total_horarios_generados", 0)),
                                elapsed_seconds=time.perf_counter() - codigo_started,
                                materias_con_horario=0,
                                materias_total=0,
                            )
                    continue

                materias_procesadas = 0
                for materias_done, materia in enumerate(materias_data, 1):
                    elapsed = time.perf_counter() - codigo_started
                    current_nrc = str(materia.get("nrc")) if materia.get("nrc") is not None else None
                    try:
                        horarios = self.transformer.transform_materia_horarios(materia)
                        if horarios:
                            horarios_totales.extend(horarios)
                            self.stats["total_nrcs_scrapeados"] += 1
                            self.stats["total_horarios_generados"] += len(horarios)
                            materias_procesadas += 1
                    except Exception as e:
                        logger.error(
                            f"Error procesando materia NRC {materia.get('nrc', '?')}: {e}"
                        )
                        self.stats["total_errores"] += 1

                    if self.progress is not None:
                        with contextlib.suppress(Exception):
                            self.progress.code_materia_done(
                                codigo=codigo,
                                materias_done=materias_done,
                                materias_total=len(materias_data),
                                nrcs_total=int(self.stats.get("total_nrcs_scrapeados", 0)),
                                horarios_total=int(self.stats.get("total_horarios_generados", 0)),
                                elapsed_seconds=elapsed,
                                current_nrc=current_nrc,
                            )

                logger.info(
                    f"Código {codigo}: {materias_procesadas}/{len(materias_data)} materias con horarios"
                )

                if self.progress is not None:
                    with contextlib.suppress(Exception):
                        self.progress.code_done(
                            codigo=codigo,
                            index=idx,
                            total=len(codigos),
                            nrcs_total=int(self.stats.get("total_nrcs_scrapeados", 0)),
                            horarios_total=int(self.stats.get("total_horarios_generados", 0)),
                            elapsed_seconds=time.perf_counter() - codigo_started,
                            materias_con_horario=materias_procesadas,
                            materias_total=len(materias_data),
                        )
                time.sleep(0.2)
            except Exception as e:
                logger.error(f"Error scrapeando código {codigo}: {e}")
                self.stats["total_errores"] += 1

        return horarios_totales

    def scrape_monitorias(self) -> list[dict[str, Any]]:
        horarios_totales: list[dict[str, Any]] = []
        logger.info("Scrapeando monitorías...")

        try:
            monitorias = getMonitorias(URL_MONITORIAS)
            if self.progress is not None:
                with contextlib.suppress(Exception):
                    self.progress.monitorias_start(total_monitorias=len(monitorias))

            for done, monitoria in enumerate(monitorias, 1):
                try:
                    horarios = self.transformer.transform_monitoria(monitoria)
                    if horarios:
                        horarios_totales.extend(horarios)
                        self.stats["total_horarios_generados"] += len(horarios)
                except Exception as e:
                    logger.warning(f"Error transformando monitoría {monitoria.get('ID')}: {e}")
                    self.stats["total_errores"] += 1

                if self.progress is not None:
                    with contextlib.suppress(Exception):
                        self.progress.monitoria_done(
                            monitorias_done=done,
                            monitorias_total=len(monitorias),
                            nrcs_total=int(self.stats.get("total_nrcs_scrapeados", 0)),
                            horarios_total=int(self.stats.get("total_horarios_generados", 0)),
                        )

            logger.info(
                f"{len(monitorias)} monitorías scrapeadas, {len(horarios_totales)} horarios generados"
            )
        except Exception as e:
            logger.error(f"Error scrapeando monitorías: {e}")
            self.stats["total_errores"] += 1

        return horarios_totales

    def save_horarios_local(self, horarios: list[dict[str, Any]], filename: str | None = None):
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"horarios_{timestamp}.json"

        output_path = self.config.output_dir / filename

        horarios_serializable = [
            {k: _serialize_json_value(v) for k, v in horario.items()} for horario in horarios
        ]
        with output_path.open("w", encoding="utf-8") as f:
            json.dump(horarios_serializable, f, indent=2, ensure_ascii=False)

        logger.info(f"Horarios guardados en {output_path}")
        return output_path

    def send_horarios(self, horarios: list[dict[str, Any]]) -> dict[str, Any]:
        if not horarios:
            return {"success": False, "message": "No hay horarios"}
        if self.client is None:
            raise RuntimeError("Cliente API no inicializado")

        stats_consolidadas = {
            "total_procesados": 0,
            "insertados": 0,
            "actualizados": 0,
            "errores": 0,
        }

        batch_size = self.config.batch_size
        total_batches = (len(horarios) + batch_size - 1) // batch_size
        logger.info(f"Enviando {len(horarios)} horarios en {total_batches} lotes de {batch_size}")

        if self.progress is not None:
            with contextlib.suppress(Exception):
                self.progress.send_start(
                    total_batches=total_batches,
                    nrcs_total=int(self.stats.get("total_nrcs_scrapeados", 0)),
                    horarios_total=len(horarios),
                )

        for batch_idx, i in enumerate(range(0, len(horarios), batch_size), 1):
            batch = horarios[i : i + batch_size]
            try:
                batch_serializable = [
                    {k: _serialize_json_value(v) for k, v in horario.items()} for horario in batch
                ]

                response = self.client.actualizar_horarios(batch_serializable)
                stats = response.get("stats", {})
                stats_consolidadas["total_procesados"] += stats.get("total_procesados", 0)
                stats_consolidadas["insertados"] += stats.get("insertados", 0)
                stats_consolidadas["actualizados"] += stats.get("actualizados", 0)
                stats_consolidadas["errores"] += stats.get("errores", 0)

                self.stats["total_enviados"] += stats.get("total_procesados", 0)
                time.sleep(0.5)
            except Exception as e:
                logger.error(f"Error enviando lote {(i // batch_size) + 1}/{total_batches}: {e}")
                self.stats["total_errores"] += len(batch)

            if self.progress is not None:
                with contextlib.suppress(Exception):
                    self.progress.send_batch_done(
                        batches_done=batch_idx,
                        batches_total=total_batches,
                        enviados_total=int(self.stats.get("total_enviados", 0)),
                        errores_total=int(self.stats.get("total_errores", 0)),
                        nrcs_total=int(self.stats.get("total_nrcs_scrapeados", 0)),
                        horarios_total=len(horarios),
                    )

        return stats_consolidadas

    def run(self) -> dict[str, Any]:
        periodo_nombre = get_nombre_periodo(self.config.datos_periodo)
        nivel_nombre = NIVELES.get(self.config.datos_nivel, self.config.datos_nivel)
        logger.info("Iniciando scrapper")
        logger.info(f"Periodo: {self.config.datos_periodo} ({periodo_nombre})")
        logger.info(f"Nivel: {self.config.datos_nivel} ({nivel_nombre})")

        if self.client is not None:
            try:
                health = self.client.health_check()
                logger.info(f"Health check: {health.get('status')}")
            except Exception as e:
                logger.warning(f"Health check falló (continuando): {e}")

        if self.config.nrc_individual:
            result = self.scrape_nrc_individual(self.config.nrc_individual)
            self.stats["fin"] = datetime.now().isoformat()
            self._save_stats()
            return result

        horarios_totales: list[dict[str, Any]] = []

        if self.config.codigos_materias:
            horarios_totales.extend(self.scrape_materias_por_codigo(self.config.codigos_materias))

        if self.config.scrape_monitorias:
            horarios_totales.extend(self.scrape_monitorias())

        if self.config.save_local and horarios_totales:
            output_path = self.save_horarios_local(horarios_totales)
            self.stats["horarios_file"] = str(output_path)

        if self.config.send_to_api and horarios_totales:
            stats_api = self.send_horarios(horarios_totales)
            self.stats.update(stats_api)

        if self.progress is not None:
            fin = datetime.now()
            with contextlib.suppress(Exception):
                self.progress.finalize(
                    nrcs_total=int(self.stats.get("total_nrcs_scrapeados", 0)),
                    horarios_total=int(self.stats.get("total_horarios_generados", 0)),
                    enviados_total=int(self.stats.get("total_enviados", 0)),
                    errores_total=int(self.stats.get("total_errores", 0)),
                    inicio=self._inicio,
                    fin=fin,
                    horarios_file=self.stats.get("horarios_file"),
                )

        self.stats["fin"] = datetime.now().isoformat()
        self._save_stats()
        return self.stats

    def _save_stats(self) -> None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        stats_path = self.config.output_dir / f"stats_{timestamp}.json"
        with stats_path.open("w", encoding="utf-8") as f:
            json.dump(self.stats, f, indent=2, ensure_ascii=False)
            logger.info(f"Estadísticas guardadas en {stats_path}")

    def __del__(self):
        if self.client is not None:
            with contextlib.suppress(Exception):
                self.client.close()
