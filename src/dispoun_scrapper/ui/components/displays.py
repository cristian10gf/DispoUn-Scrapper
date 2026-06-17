"""
Componentes de visualización de datos.

Widgets para mostrar tablas, métricas y gráficos.
"""

from typing import Any

import altair as alt
import pandas as pd
import streamlit as st

from .._constants import DIAS_NOMBRES, es_virtual_df, es_virtual_nrc


def display_grupos_comparison(schedule: pd.DataFrame, title: str = "📊 Comparación de Grupos"):
    """Compara los NRC/grupos de una materia por ocupación y disponibilidad."""
    if schedule.empty or not {"nrc", "matriculados"}.issubset(schedule.columns):
        return
    cols = ["nrc", "nombre_materia", "grupo", "profesor", "matriculados", "cupos", "modalidad"]
    cols = [c for c in cols if c in schedule.columns]
    grupos = schedule.drop_duplicates(subset="nrc")[cols].copy()
    # Marca virtual por NRC: True si cualquier sesión del NRC cumple la regla.
    virt_cols = [c for c in ["nrc", "modalidad", "nombre_salon", "dia"] if c in schedule.columns]
    virtual_por_nrc = (
        schedule[virt_cols]
        .assign(virt=es_virtual_df(schedule))
        .groupby("nrc")["virt"]
        .any()
    )
    grupos["virtual"] = grupos["nrc"].map(virtual_por_nrc).fillna(False)
    grupos["virtual"] = grupos["virtual"].map({True: "🌐 Sí", False: ""})
    # `cupos` del SIA = disponibles; capacidad = matriculados + disponibles.
    grupos["matriculados"] = grupos["matriculados"].fillna(0)
    grupos["disponibles"] = grupos.get("cupos", 0).fillna(0)
    grupos["capacidad"] = grupos["matriculados"] + grupos["disponibles"]
    grupos["ocupacion_%"] = (
        grupos["matriculados"] / grupos["capacidad"].replace(0, 1) * 100
    ).round(1)
    grupos["nrc"] = grupos["nrc"].astype("Int64")
    grupos = grupos.drop(columns=["cupos"], errors="ignore").sort_values("ocupacion_%", ascending=False)

    # Etiqueta legible para el eje Y del chart: "MATERIA · G01 (NRC 1234)"
    grupos["etiqueta"] = (
        grupos.get("nombre_materia", pd.Series("", index=grupos.index)).fillna("").str[:25]
        + " · G"
        + grupos["grupo"].astype(str).str.zfill(2)
        + " (NRC "
        + grupos["nrc"].astype(str)
        + ")"
    )

    st.subheader(title)
    c1, c2, c3 = st.columns(3, border=True)
    c1.metric("Grupos", len(grupos))
    c2.metric("Cupos Disponibles", int(grupos["disponibles"].sum()))
    llenos = int((grupos["disponibles"] == 0).sum())
    c3.metric("Grupos Llenos", llenos, delta=None if not llenos else "sin cupo", delta_color="off")

    chart = (
        alt.Chart(grupos)
        .transform_fold(["matriculados", "disponibles"], as_=["tipo", "valor"])
        .mark_bar()
        .encode(
            x=alt.X("valor:Q", title="Estudiantes", stack="zero"),
            y=alt.Y("etiqueta:N", title="", sort="-x"),
            color=alt.Color(
                "tipo:N",
                title="",
                scale=alt.Scale(domain=["matriculados", "disponibles"], range=["#FF6B6B", "#4ECDC4"]),
            ),
            tooltip=[
                alt.Tooltip("etiqueta:N", title="Grupo"),
                alt.Tooltip("profesor:N", title="Profesor"),
                alt.Tooltip("matriculados:Q", title="Matriculados"),
                alt.Tooltip("disponibles:Q", title="Disponibles"),
                alt.Tooltip("ocupacion_%:Q", title="Ocupación %"),
            ],
        )
        .properties(height=max(120, 40 * len(grupos)))
    )
    st.altair_chart(chart)

    tabla = grupos.drop(columns=["etiqueta"], errors="ignore")
    st.dataframe(
        tabla,
        hide_index=True,
        column_config={
            "ocupacion_%": st.column_config.ProgressColumn(
                "Ocupación", format="%.0f%%", min_value=0, max_value=100
            ),
        },
    )


def display_metric_cards(metrics: dict[str, Any], columns: int = 4):
    items = list(metrics.items())
    for start in range(0, len(items), columns):
        row = items[start : start + columns]
        cols = st.columns(columns, border=True)
        for col, (name, value) in zip(cols, row, strict=False):
            col.metric(name.replace("_", " ").title(), value)


def display_dataframe(
    df: pd.DataFrame,
    title: str | None = None,
    height: int | None = None,
    hide_index: bool = True,
    column_config: dict | None = None,
):
    if title:
        st.subheader(title)

    if df.empty:
        st.info("No hay datos para mostrar")
        return

    if "dia" in df.columns:
        df = df.copy()
        df["dia"] = df["dia"].map(lambda x: DIAS_NOMBRES.get(x, x))

    df_kwargs: dict[str, Any] = {
        "hide_index": hide_index,
    }
    if height is not None:
        df_kwargs["height"] = height
    if column_config is not None:
        df_kwargs["column_config"] = column_config

    st.dataframe(df, **df_kwargs)


def display_horario_salon(horarios: pd.DataFrame, salon: str, bloque: str | None = None):
    st.subheader(f"📍 Horario del Salón: {salon}")
    if bloque:
        st.caption(f"Ubicación: {bloque}")

    if horarios.empty:
        st.success("✅ Este salón no tiene clases programadas")
        return

    tabs = st.tabs(["📅 Calendario", "📋 Por Día", "📊 Tabla"])

    with tabs[0]:
        display_calendar_view(horarios, title="", show_legend=True)

    with tabs[1]:
        virt_mask_sal = es_virtual_df(horarios) if not horarios.empty else pd.Series([], dtype=bool)
        for dia_code in ["L", "M", "X", "J", "V", "S"]:
            dia_horarios = horarios[horarios["dia"] == dia_code]
            if dia_horarios.empty:
                continue

            dia_nombre = DIAS_NOMBRES.get(dia_code, dia_code)
            with st.expander(f"📅 {dia_nombre} ({len(dia_horarios)} clases)", expanded=True):
                for idx, row in dia_horarios.iterrows():
                    virt_icon = " 🌐" if virt_mask_sal.get(idx, False) else ""
                    st.markdown(
                        f"**{row['hora_inicio']} - {row['hora_fin']}**{virt_icon}  \n"
                        f"📚 {row['nombre_materia']}  \n"
                        f"👤 {row['profesor']}  \n"
                        f"🔢 NRC: {row['nrc']} | Grupo: {row['grupo']}"
                    )
                    st.divider()

    with tabs[2]:
        display_dataframe(horarios)


def display_horario_profesor(
    horarios: pd.DataFrame,
    profesor: str,
    summary: dict[str, Any] | None = None,
):
    st.subheader(f"👤 Horario de: {profesor}")

    if summary:
        cols = st.columns(4)
        cols[0].metric("Clases", summary.get("total_clases", 0))
        cols[1].metric("Materias", summary.get("materias_unicas", 0))
        cols[2].metric("Horas/Semana", summary.get("horas_semanales", 0))
        cols[3].metric("NRCs", summary.get("nrcs", 0))

    if horarios.empty:
        st.info("No se encontraron horarios")
        return

    tabs = st.tabs(["📅 Calendario", "📋 Por Día", "📊 Tabla Completa"])

    with tabs[0]:
        display_calendar_view(horarios, title="", show_legend=True)

    with tabs[1]:
        virt_mask = es_virtual_df(horarios) if not horarios.empty else pd.Series([], dtype=bool)
        for dia_code in ["L", "M", "X", "J", "V", "S"]:
            dia_horarios = horarios[horarios["dia"] == dia_code]
            if dia_horarios.empty:
                continue

            dia_nombre = DIAS_NOMBRES.get(dia_code, dia_code)
            with st.expander(f"{dia_nombre}", expanded=True):
                for idx, row in dia_horarios.iterrows():
                    virt_icon = " 🌐" if virt_mask.get(idx, False) else ""
                    col1, col2 = st.columns([1, 3])
                    with col1:
                        st.write(f"**{row['hora_inicio']} - {row['hora_fin']}**")
                    with col2:
                        st.write(f"📚 {row['nombre_materia']}{virt_icon}")
                        st.caption(f"📍 {row['nombre_salon']} ({row['nombre_bloque']})")

    with tabs[2]:
        display_dataframe(horarios)


def _display_ocupacion(matriculados: Any, disponibles: Any) -> None:
    # En los datos del SIA `cupos` = cupos DISPONIBLES, no la capacidad total.
    mat = int(matriculados) if pd.notna(matriculados) else 0
    disp = int(disponibles) if pd.notna(disponibles) else 0
    capacidad = mat + disp
    ratio = mat / capacidad if capacidad else 0.0
    c1, c2 = st.columns(2)
    c1.metric("Matriculados", f"{mat} / {capacidad}")
    c2.metric("Disponibles", disp, delta=None if disp else "Lleno",
              delta_color="off")
    st.progress(ratio, text=f"Ocupación {ratio:.0%}")


def display_nrc_info(nrc_info: dict[str, Any]):
    if not nrc_info.get("encontrado"):
        st.warning(f"NRC {nrc_info.get('nrc')} no encontrado")
        return

    virtual = es_virtual_nrc(nrc_info)
    badge = "  🌐 Virtual" if virtual else ""
    st.subheader(f"🔢 NRC: {nrc_info['nrc']} · {nrc_info['nombre_materia']}{badge}")

    col1, col2 = st.columns(2)
    with col1:
        st.markdown(
            f"- **Código:** {nrc_info['codigo_conjunto']}\n"
            f"- **Grupo:** {nrc_info['grupo']}\n"
            f"- **Modalidad:** {nrc_info['modalidad']}\n"
            f"- **Profesor:** {nrc_info['profesor']}\n"
            f"- **Departamento:** {nrc_info['departamento']}"
        )
    with col2:
        _display_ocupacion(nrc_info.get("matriculados"), nrc_info.get("cupos"))

    st.markdown("### 📅 Horarios")
    for h in nrc_info.get("horarios", []):
        st.markdown(
            f"- **{h['dia']}:** {h['hora_inicio']} - {h['hora_fin']} "
            f"📍 {h['salon']} ({h['bloque']})"
        )


def display_heatmap(data: pd.DataFrame, title: str = "Distribución"):
    if title:
        st.subheader(title)

    if data.empty:
        st.info("No hay datos para el heatmap")
        return

    # pivot (hora x dia) -> formato largo para altair
    long = data.reset_index().melt(id_vars=data.index.name or "index", var_name="dia", value_name="clases")
    long = long.rename(columns={long.columns[0]: "hora"})
    long["dia"] = long["dia"].map(lambda d: DIAS_NOMBRES.get(d, d))
    dia_order = [DIAS_NOMBRES[d] for d in "LMXJVSD" if d in data.columns]

    chart = (
        alt.Chart(long)
        .mark_rect()
        .encode(
            x=alt.X("dia:N", title="Día", sort=dia_order),
            y=alt.Y("hora:O", title="Hora"),
            color=alt.Color("clases:Q", title="Clases", scale=alt.Scale(scheme="orangered")),
            tooltip=["dia", "hora", "clases"],
        )
        .properties(height=380)
    )
    st.altair_chart(chart)


COLORES_CALENDARIO = [
    "#FF6B6B",
    "#4ECDC4",
    "#45B7D1",
    "#96CEB4",
    "#FFEAA7",
    "#DDA0DD",
    "#98D8C8",
    "#F7DC6F",
    "#BB8FCE",
    "#85C1E9",
    "#F8B500",
    "#00CED1",
    "#FF7F50",
    "#9ACD32",
    "#DEB887",
]


def _time_to_minutes(time_str: str) -> int:
    try:
        parts = time_str.split(":")
        return int(parts[0]) * 60 + int(parts[1])
    except (ValueError, IndexError):
        return 0


def _get_time_slots(start_hour: int = 6, end_hour: int = 21) -> list[str]:
    slots = []
    for hour in range(start_hour, end_hour + 1):
        slots.append(f"{hour:02d}:00")
    return slots


def display_calendar_view(horarios: pd.DataFrame, title: str = "📅 Vista Calendario", show_legend: bool = True):
    if horarios.empty:
        st.info("No hay horarios para mostrar en el calendario")
        return

    st.subheader(title)

    dias_orden = ["L", "M", "X", "J", "V", "S"]
    dias_nombres = ["LUNES", "MARTES", "MIÉRCOLES", "JUEVES", "VIERNES", "SÁBADO"]

    materias_unicas = horarios["nombre_materia"].unique().tolist()
    colores_materia = {
        materia: COLORES_CALENDARIO[i % len(COLORES_CALENDARIO)]
        for i, materia in enumerate(materias_unicas)
    }

    min_hora = 6
    max_hora = 21
    if not horarios.empty:
        try:
            min_hora = max(6, min(_time_to_minutes(h) // 60 for h in horarios["hora_inicio"]) - 1)
            max_hora = min(22, max(_time_to_minutes(h) // 60 for h in horarios["hora_fin"]) + 1)
        except (ValueError, TypeError):
            pass

    time_slots = _get_time_slots(min_hora, max_hora)

    html = """
    <style>
        .calendar-container {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            overflow-x: auto;
        }
        .calendar-table {
            width: 100%;
            border-collapse: collapse;
            font-size: 12px;
            min-width: 700px;
        }
        .calendar-table th {
            background-color: rgba(128, 128, 128, 0.2);
            padding: 10px 5px;
            text-align: center;
            font-weight: 600;
            border: 1px solid rgba(128, 128, 128, 0.3);
            color: inherit;
        }
        .calendar-table td {
            border: 1px solid rgba(128, 128, 128, 0.3);
            padding: 2px;
            height: 35px;
            vertical-align: top;
            position: relative;
        }
        .time-cell {
            background-color: rgba(128, 128, 128, 0.1);
            text-align: right;
            padding-right: 8px !important;
            font-weight: 500;
            color: inherit;
            opacity: 0.8;
            width: 70px;
            min-width: 70px;
        }
        .class-block {
            border-radius: 4px;
            padding: 4px 6px;
            margin: 1px;
            font-size: 11px;
            line-height: 1.3;
            overflow: hidden;
            box-shadow: 0 1px 3px rgba(0,0,0,0.2);
            color: #1a1a1a;
        }
        .class-block .materia {
            font-weight: 700;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            color: #1a1a1a;
        }
        .class-block .detalle {
            font-size: 10px;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            color: #333;
        }
        .legend-container {
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
            margin-top: 15px;
            padding: 10px;
            background-color: rgba(128, 128, 128, 0.1);
            border-radius: 8px;
        }
        .legend-item {
            display: flex;
            align-items: center;
            padding: 8px 12px;
            border-radius: 6px;
            font-size: 11px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.2);
            color: #1a1a1a;
        }
        .legend-item .info {
            display: flex;
            flex-direction: column;
        }
        .legend-item .materia-name {
            font-weight: 700;
            color: #1a1a1a;
        }
        .legend-item .materia-detail {
            font-size: 10px;
            color: #333;
        }
    </style>
    <div class="calendar-container">
    <table class="calendar-table">
    <thead>
        <tr>
            <th></th>
    """

    for dia_nombre in dias_nombres:
        html += f"<th>{dia_nombre}</th>"
    html += "</tr></thead><tbody>"

    ocupadas: dict[tuple[int, int], bool] = {}

    for slot_idx, slot in enumerate(time_slots):
        slot_minutes = _time_to_minutes(slot)
        next_slot_minutes = slot_minutes + 60

        html += f"<tr><td class='time-cell'>{slot}</td>"

        for dia_idx, dia in enumerate(dias_orden):
            if (slot_idx, dia_idx) in ocupadas:
                continue

            clases_en_slot = horarios[
                (horarios["dia"] == dia)
                & (horarios["hora_inicio"].apply(_time_to_minutes) >= slot_minutes)
                & (horarios["hora_inicio"].apply(_time_to_minutes) < next_slot_minutes)
            ]

            if clases_en_slot.empty:
                html += "<td></td>"
            else:
                cell_content = ""
                max_rowspan = 1

                for _, clase in clases_en_slot.iterrows():
                    color = colores_materia.get(clase["nombre_materia"], "#f0f0f0")
                    inicio_min = _time_to_minutes(str(clase["hora_inicio"]))
                    fin_min = _time_to_minutes(str(clase["hora_fin"]))
                    duracion_horas = max(1, (fin_min - inicio_min) // 60)
                    max_rowspan = max(max_rowspan, duracion_horas)

                    salon_info = ""
                    if "nombre_salon" in clase.index and pd.notna(clase["nombre_salon"]):
                        salon_info = f" 📍 {clase['nombre_salon']}"

                    profesor = clase.get("profesor", "") or ""
                    nrc = clase.get("nrc", "") or ""
                    grupo = clase.get("grupo", "") or ""

                    cell_content += f"""
                    <div class="class-block" style="background-color: {color};">
                        <div class="materia">{clase['nombre_materia'][:30]}</div>
                        <div class="detalle">👤 {profesor[:25]}</div>
                        <div class="detalle">NRC: {nrc} | Grupo: {grupo}{salon_info}</div>
                    </div>
                    """

                for r in range(1, max_rowspan):
                    if slot_idx + r < len(time_slots):
                        ocupadas[(slot_idx + r, dia_idx)] = True

                rowspan_attr = f'rowspan="{max_rowspan}"' if max_rowspan > 1 else ""
                html += f"<td {rowspan_attr}>{cell_content}</td>"

        html += "</tr>"

    html += "</tbody></table>"

    if show_legend and materias_unicas:
        html += '<div class="legend-container">'
        for materia in materias_unicas:
            color = colores_materia[materia]
            info = horarios[horarios["nombre_materia"] == materia].iloc[0]
            nrc = info.get("nrc", "")
            profesor = info.get("profesor", "")[:30] if info.get("profesor") else ""
            cupos = info.get("cupos", "")
            cupos_html = f"<span class='materia-detail'>{cupos} Cupos</span>" if cupos else ""

            html += f"""
            <div class="legend-item" style="background-color: {color};">
                <div class="info">
                    <span class="materia-name">{materia[:25]}</span>
                    <span class="materia-detail">NRC {nrc}</span>
                    <span class="materia-detail">{profesor}</span>
                    {cupos_html}
                </div>
            </div>
            """
        html += "</div>"

    html += "</div>"

    st.html(html)
