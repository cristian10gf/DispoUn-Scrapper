"""
Componentes de visualización de datos.

Widgets para mostrar tablas, métricas y gráficos.
"""

from typing import Any

import pandas as pd
import streamlit as st

DIAS_NOMBRES = {
    "L": "Lunes",
    "M": "Martes",
    "X": "Miércoles",
    "J": "Jueves",
    "V": "Viernes",
    "S": "Sábado",
    "D": "Domingo",
}


def display_metric_cards(metrics: dict[str, Any], columns: int = 4):
    cols = st.columns(columns)

    for idx, (name, value) in enumerate(metrics.items()):
        col_idx = idx % columns
        with cols[col_idx]:
            display_name = name.replace("_", " ").title()
            st.metric(display_name, value)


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
        "use_container_width": True,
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
        for dia_code in ["L", "M", "X", "J", "V", "S"]:
            dia_horarios = horarios[horarios["dia"] == dia_code]
            if dia_horarios.empty:
                continue

            dia_nombre = DIAS_NOMBRES.get(dia_code, dia_code)
            with st.expander(f"📅 {dia_nombre} ({len(dia_horarios)} clases)", expanded=True):
                for _, row in dia_horarios.iterrows():
                    st.markdown(
                        f"""
                        **{row['hora_inicio']} - {row['hora_fin']}**
                        📚 {row['nombre_materia']}
                        👤 {row['profesor']}
                        🔢 NRC: {row['nrc']} | Grupo: {row['grupo']}
                        """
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
        for dia_code in ["L", "M", "X", "J", "V", "S"]:
            dia_horarios = horarios[horarios["dia"] == dia_code]
            if dia_horarios.empty:
                continue

            dia_nombre = DIAS_NOMBRES.get(dia_code, dia_code)
            with st.expander(f"{dia_nombre}", expanded=True):
                for _, row in dia_horarios.iterrows():
                    col1, col2 = st.columns([1, 3])
                    with col1:
                        st.write(f"**{row['hora_inicio']} - {row['hora_fin']}**")
                    with col2:
                        st.write(f"📚 {row['nombre_materia']}")
                        st.caption(f"📍 {row['nombre_salon']} ({row['nombre_bloque']})")

    with tabs[2]:
        display_dataframe(horarios)


def display_nrc_info(nrc_info: dict[str, Any]):
    if not nrc_info.get("encontrado"):
        st.warning(f"NRC {nrc_info.get('nrc')} no encontrado")
        return

    st.subheader(f"🔢 NRC: {nrc_info['nrc']}")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown(
            f"""
            **Materia:** {nrc_info['nombre_materia']}
            **Código:** {nrc_info['codigo_conjunto']}
            **Grupo:** {nrc_info['grupo']}
            **Modalidad:** {nrc_info['modalidad']}
            """
        )

    with col2:
        st.markdown(
            f"""
            **Profesor:** {nrc_info['profesor']}
            **Departamento:** {nrc_info['departamento']}
            **Cupos:** {nrc_info['cupos']}
            **Matriculados:** {nrc_info['matriculados']}
            """
        )

    st.markdown("### 📅 Horarios")
    for h in nrc_info.get("horarios", []):
        st.markdown(
            f"- **{h['dia']}:** {h['hora_inicio']} - {h['hora_fin']} "
            f"📍 {h['salon']} ({h['bloque']})"
        )


def display_heatmap(data: pd.DataFrame, title: str = "Distribución"):
    st.subheader(title)

    if data.empty:
        st.info("No hay datos para el heatmap")
        return

    data.columns = [DIAS_NOMBRES.get(c, c) for c in data.columns]

    def _color_cell(val):
        if pd.isna(val) or val == 0:
            return "background-color: #f0f0f0"
        max_val = data.max().max() if data.max().max() > 0 else 1
        ratio = min(val / max_val, 1.0)
        r = 255
        g = int(255 * (1 - ratio * 0.7))
        b = int(255 * (1 - ratio))
        return f"background-color: rgb({r},{g},{b})"

    st.dataframe(data.style.map(_color_cell), use_container_width=True)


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


def display_distribution_chart(
    df: pd.DataFrame,
    x_col: str,
    y_col: str,
    title: str,
    chart_type: str = "bar",
):
    st.subheader(title)

    if df.empty:
        st.info("No hay datos para mostrar")
        return

    chart_data = df.set_index(x_col)[[y_col]]

    if chart_type == "bar":
        st.bar_chart(chart_data)
    else:
        st.line_chart(chart_data)
