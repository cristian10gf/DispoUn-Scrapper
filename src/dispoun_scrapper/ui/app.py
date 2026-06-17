"""
Aplicación principal de Streamlit para análisis de datos del scrapper.

Interfaz gráfica para visualizar horarios, disponibilidad y distribuciones
sin necesidad de base de datos.
"""

import os

# `streamlit run app.py` ejecuta este archivo como script suelto (sin paquete),
# rompiendo los imports relativos. Restauramos el contexto de paquete.
if __package__ in (None, ""):
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    __package__ = "dispoun_scrapper.ui"

import pandas as pd
import streamlit as st

from ..infra.paths import default_runs_dir
from ._constants import DIAS_NOMBRES
from .analyzers import AvailabilityAnalyzer, DistributionAnalyzer, ScheduleAnalyzer
from .components.displays import (
    display_calendar_view,
    display_dataframe,
    display_grupos_comparison,
    display_heatmap,
    display_horario_profesor,
    display_horario_salon,
    display_metric_cards,
    display_nrc_info,
)
from .components.inputs import (
    bloque_selector,
    dia_selector,
    hora_selector,
    multi_materia_selector,
    nrc_input,
    search_input,
)
from .loaders import DataLoader, ScrapperData

PAGE_CONFIG = {
    "page_title": "DispoUn - Análisis de Horarios",
    "page_icon": "📊",
    "layout": "wide",
    "initial_sidebar_state": "expanded",
}


def init_session_state():
    if "data" not in st.session_state:
        st.session_state.data = None
    if "filename" not in st.session_state:
        st.session_state.filename = None


def _maybe_autoload_from_env() -> None:
    if st.session_state.data is not None:
        return
    data_file = os.environ.get("DISPOUN_SCRAPPER_DATA_FILE")
    if not data_file:
        return
    try:
        data = DataLoader.load_file(data_file)
        st.session_state.data = data
        st.session_state.filename = str(data_file)
    except Exception:
        return


def render_sidebar():
    with st.sidebar:
        st.title("📊 DispoUn Analyzer")
        st.markdown("---")

        st.subheader("📁 Cargar Datos")

        uploaded_file = st.file_uploader(
            "Sube archivo JSON del scrapper",
            type=["json"],
            help="Archivo horarios_*.json generado por el scrapper",
        )

        if uploaded_file:
            try:
                data = DataLoader.load_from_bytes(uploaded_file.getvalue(), uploaded_file.name)
                st.session_state.data = data
                st.session_state.filename = uploaded_file.name
                st.success(f"✅ Cargados {data.total_registros:,} registros")
            except Exception as e:
                st.error(f"Error cargando archivo: {e}")

        st.markdown("---")

        st.subheader("📂 Archivos Recientes")

        sample_files = DataLoader.get_sample_files()
        if sample_files:
            selected_file = st.selectbox(
                "Selecciona un archivo",
                options=[""] + [f.name for f in sample_files],
                format_func=lambda x: "Seleccionar..." if x == "" else x,
            )

            if selected_file and st.button("Cargar archivo"):
                file_path = next((f for f in sample_files if f.name == selected_file), None)
                if file_path:
                    try:
                        data = DataLoader.load_file(file_path)
                        st.session_state.data = data
                        st.session_state.filename = selected_file
                        st.success(f"✅ Cargados {data.total_registros:,} registros")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error: {e}")
        else:
            st.info(f"No hay archivos en {default_runs_dir()}")

        if st.session_state.data:
            st.markdown("---")
            st.subheader("📋 Archivo Actual")
            st.caption(st.session_state.filename)
            st.metric("Total Registros", f"{st.session_state.data.total_registros:,}")


def render_home(data: ScrapperData):
    st.title("🏠 Resumen General")

    analyzer = DistributionAnalyzer(data)
    stats = analyzer.get_general_stats()

    st.subheader("📈 Estadísticas Generales")
    display_metric_cards(
        {
            "Total Horarios": f"{stats['total_horarios']:,}",
            "NRCs": f"{stats['total_nrcs']:,}",
            "Materias": f"{stats['total_materias']:,}",
            "Profesores": f"{stats['total_profesores']:,}",
            "Salones": f"{stats['total_salones']:,}",
            "Bloques": f"{stats['total_bloques']:,}",
            "Cupos Disponibles": f"{stats['cupos_totales']:,}",
            "Matriculados": f"{stats['matriculados_totales']:,}",
        },
        columns=4,
    )

    st.markdown("---")

    col1, col2 = st.columns(2)

    with col1, st.container(border=True):
        st.subheader("📊 Clases por Bloque")
        dist_bloque = analyzer.get_distribution_by_bloque()
        st.bar_chart(dist_bloque.head(12), x="nombre_bloque", y="clases", horizontal=True)

    with col2, st.container(border=True):
        st.subheader("📅 Clases por Día")
        dist_dia = analyzer.get_distribution_by_dia()
        st.bar_chart(dist_dia, x="dia_nombre", y="clases")

    st.subheader("🗓️ Mapa de Calor: Clases por Día y Hora")
    heatmap_data = analyzer.get_heatmap_data()
    display_heatmap(heatmap_data, title="")

    st.markdown("---")
    col3, col4 = st.columns(2)

    with col3, st.container(border=True):
        st.subheader("🕐 Clases por Franja Horaria")
        df_h = data.df.copy()
        df_h["hora_num"] = df_h["hora_inicio"].str[:2].apply(pd.to_numeric, errors="coerce")
        df_h["franja"] = df_h["hora_num"].apply(
            lambda h: "Sin hora" if pd.isna(h)
            else ("Mañana (6-12)" if h < 12 else ("Tarde (12-17)" if h < 17 else "Noche (17-22)"))
        )
        franja_dist = df_h.groupby("franja").size().reset_index(name="clases")
        franja_order = ["Mañana (6-12)", "Tarde (12-17)", "Noche (17-22)", "Sin hora"]
        import altair as alt
        st.altair_chart(
            alt.Chart(franja_dist)
            .mark_bar()
            .encode(
                x=alt.X("clases:Q", title="Clases"),
                y=alt.Y("franja:N", sort=franja_order, title=""),
                color=alt.value("#4C78A8"),
                tooltip=["franja", "clases"],
            )
            .properties(height=160)
        )

    with col4, st.container(border=True):
        st.subheader("⏱️ Distribución de Duración de Clases")
        df_d = data.df.copy()

        def _to_min(t: str) -> int | None:
            try:
                h, m = str(t).split(":")[:2]
                return int(h) * 60 + int(m)
            except Exception:
                return None

        df_d["dur_min"] = df_d.apply(
            lambda r: (_to_min(r["hora_fin"]) or 0) - (_to_min(r["hora_inicio"]) or 0), axis=1
        )
        df_d = df_d[df_d["dur_min"] > 0]
        dur_dist = (
            df_d["dur_min"]
            .value_counts()
            .reset_index()
            .rename(columns={"dur_min": "minutos", "count": "clases"})
            .sort_values("minutos")
        )
        st.bar_chart(dur_dist, x="minutos", y="clases")
        st.caption("Duración en minutos de cada sesión programada")


def render_disponibilidad(data: ScrapperData):
    st.title("📍 Disponibilidad de Salones")
    analyzer = AvailabilityAnalyzer(data)
    tabs = st.tabs(["🔍 Buscar Disponibles", "📊 Ocupación por Salón", "📋 Horario de Salón"])

    with tabs[0]:
        st.subheader("Buscar Salones Disponibles")
        col1, col2, col3 = st.columns(3)

        with col1:
            dia = dia_selector("Día", include_all=False, key="disp_dia")
        with col2:
            hora_inicio = hora_selector("Hora Inicio", 8, 0, key="disp_h_ini")
        with col3:
            hora_fin = hora_selector("Hora Fin", 10, 0, key="disp_h_fin")

        bloque = bloque_selector(data.bloques, key="disp_bloque")

        if st.button("🔍 Buscar Disponibles", type="primary"):
            if dia:
                available = analyzer.find_available_salons(dia, hora_inicio, hora_fin, bloque)
                st.success(f"✅ {len(available)} salones disponibles")
                if available:
                    display_dataframe(
                        pd.DataFrame(available),
                        title=f"Salones disponibles el {DIAS_NOMBRES.get(dia, dia)} "
                        f"de {hora_inicio.strftime('%H:%M')} a {hora_fin.strftime('%H:%M')}",
                    )
            else:
                st.warning("Selecciona un día")

    with tabs[1]:
        st.subheader("Ocupación por Salón")

        col1, col2 = st.columns(2)
        with col1:
            filter_bloque = bloque_selector(data.bloques, key="ocup_bloque")
        with col2:
            filter_dia = dia_selector("Filtrar por día", key="ocup_dia")

        summary = analyzer.get_disponibility_summary(filter_bloque, filter_dia)
        if not summary.empty:
            por_carga = summary.sort_values("horas_ocupadas", ascending=False)
            c1, c2, c3 = st.columns(3, border=True)
            c1.metric("Salones", len(summary))
            c2.metric("Total Clases", int(summary["clases"].sum()))
            c3.metric("Salón más Cargado", por_carga.iloc[0]["salon"],
                      delta=f"{por_carga.iloc[0]['horas_ocupadas']:.0f} h", delta_color="off")
            st.caption("Horas únicas ocupadas (intervalos solapados se fusionan; virtuales como EMP aparecen altos porque cubren franjas largas).")
            st.bar_chart(por_carga.head(20), x="salon", y="horas_ocupadas", horizontal=True)
        display_dataframe(
            summary,
            title="Detalle por Salón",
            column_config={
                "ocupacion_%": st.column_config.ProgressColumn(
                    "Ocupación", format="%.0f%%", min_value=0, max_value=100
                ),
            },
        )

    with tabs[2]:
        st.subheader("Horario de un Salón")

        salon = st.selectbox("Selecciona salón", options=["", *data.salones], key="salon_sel")
        if salon:
            salon_df = data.df[data.df["nombre_salon"] == salon]
            bloque_salon = salon_df["nombre_bloque"].iloc[0] if len(salon_df) > 0 else None

            horarios = analyzer.get_salon_schedule(salon)
            display_horario_salon(horarios, salon, bloque_salon)

            st.markdown("---")
            st.subheader("⏰ Slots Disponibles por Día")

            for dia_code in ["L", "M", "X", "J", "V"]:
                slots = analyzer.get_available_slots(salon, dia_code)
                if slots:
                    dia_nombre = DIAS_NOMBRES.get(dia_code, dia_code)
                    with st.expander(f"{dia_nombre} - {len(slots)} slots libres"):
                        for slot in slots:
                            st.write(
                                f"🕐 {slot['inicio']} - {slot['fin']} ({slot['duracion_minutos']} min)"
                            )


def render_profesores(data: ScrapperData):
    st.title("👤 Horarios de Profesores")
    analyzer = ScheduleAnalyzer(data)
    tabs = st.tabs(["🔍 Buscar Profesor", "📋 Todos los Profesores"])

    with tabs[0]:
        query = search_input("Buscar profesor", "Nombre del profesor...", key="prof_search")
        if query and len(query) >= 2:
            all_profesores = data.profesores
            coincidencias = [p for p in all_profesores if query.lower() in p.lower()]

            if not coincidencias:
                st.warning(f"No se encontraron profesores con '{query}'")
            elif len(coincidencias) == 1:
                profesor_sel = coincidencias[0]
                schedule = analyzer.get_profesor_schedule(profesor_sel, include_partial_match=False)
                summary = analyzer.get_profesor_summary(profesor_sel)
                display_horario_profesor(schedule, profesor_sel, summary)
            else:
                st.info(f"📊 {len(coincidencias)} profesores encontrados")
                profesor_sel = st.selectbox(
                    "Selecciona un profesor:",
                    options=[""] + coincidencias,
                    key="prof_selector",
                    format_func=lambda x: "-- Seleccionar --" if x == "" else x,
                )
                if profesor_sel:
                    schedule = analyzer.get_profesor_schedule(profesor_sel, include_partial_match=False)
                    summary = analyzer.get_profesor_summary(profesor_sel)
                    display_horario_profesor(schedule, profesor_sel, summary)
        else:
            st.info("Escribe al menos 2 caracteres para buscar")

            st.markdown("---")
            st.subheader("👥 Profesores con más clases")
            dist = DistributionAnalyzer(data)
            top_prof = dist.get_top_profesores(15)
            st.bar_chart(top_prof, x="profesor", y="clases", horizontal=True)
            display_dataframe(top_prof)

    with tabs[1]:
        st.subheader("📋 Lista Completa de Profesores")

        all_profesores = data.profesores
        st.info(f"📊 Total: {len(all_profesores)} profesores")

        profesor_sel = st.selectbox(
            "Selecciona un profesor:",
            options=[""] + all_profesores,
            key="prof_list_selector",
            format_func=lambda x: "-- Seleccionar --" if x == "" else x,
        )

        if profesor_sel:
            schedule = analyzer.get_profesor_schedule(profesor_sel, include_partial_match=False)
            summary = analyzer.get_profesor_summary(profesor_sel)
            display_horario_profesor(schedule, profesor_sel, summary)


def render_materias(data: ScrapperData):
    st.title("📚 Horarios de Materias")
    analyzer = ScheduleAnalyzer(data)
    tabs = st.tabs(["🔍 Buscar Materia", "📋 Todas las Materias", "📁 Por Conjunto"])

    with tabs[0]:
        query = search_input("Buscar materia", "Nombre de la materia...", key="mat_search")

        if query and len(query) >= 2:
            all_materias = data.materias
            coincidencias = [m for m in all_materias if query.lower() in m.lower()]

            if not coincidencias:
                st.warning(f"No se encontraron materias con '{query}'")
            elif len(coincidencias) == 1:
                materia_sel = coincidencias[0]
                schedule = analyzer.get_materia_schedule(materia_sel)

                st.success(f"✅ {materia_sel}")
                nrcs = schedule["nrc"].unique()
                st.info(f"📊 {len(nrcs)} grupos diferentes")

                view_tabs = st.tabs(["📅 Calendario", "📊 Grupos", "📋 Tabla"])
                with view_tabs[0]:
                    display_calendar_view(schedule, title="", show_legend=True)
                with view_tabs[1]:
                    display_grupos_comparison(schedule, title="")
                with view_tabs[2]:
                    display_dataframe(schedule)
            else:
                st.info(f"📊 {len(coincidencias)} materias encontradas")

                materia_sel = st.selectbox(
                    "Selecciona una materia:",
                    options=[""] + coincidencias,
                    key="mat_selector",
                    format_func=lambda x: "-- Seleccionar --" if x == "" else x,
                )

                if materia_sel:
                    schedule = analyzer.get_materia_schedule(materia_sel)

                    nrcs = schedule["nrc"].unique()
                    st.success(f"📊 {len(nrcs)} grupos diferentes")

                    view_tabs = st.tabs(["📅 Calendario", "📊 Grupos", "📋 Tabla"])
                    with view_tabs[0]:
                        display_calendar_view(schedule, title="", show_legend=True)
                    with view_tabs[1]:
                        display_grupos_comparison(schedule, title="")
                    with view_tabs[2]:
                        display_dataframe(schedule)
        else:
            st.info("Escribe al menos 2 caracteres para buscar")

    with tabs[1]:
        st.subheader("📋 Seleccionar Materias")
        selected = multi_materia_selector(
            data.materias,
            "Selecciona hasta 5 materias",
            max_selections=5,
            key="multi_mat",
        )
        if selected:
            schedule = analyzer.get_materias_multiple(selected)
            st.success(f"✅ {len(schedule)} horarios de {len(selected)} materias")

            view_tabs = st.tabs(["📅 Calendario", "📊 Tabla"])
            with view_tabs[0]:
                display_calendar_view(schedule, title="", show_legend=True)
            with view_tabs[1]:
                display_dataframe(schedule, height=500)

    with tabs[2]:
        st.subheader("Materias por Código de Conjunto")
        conjunto = st.selectbox("Selecciona conjunto", options=["", *data.conjuntos], key="conjunto_sel")

        if conjunto:
            summary = analyzer.get_conjunto_summary(conjunto)

            if summary.get("encontrado"):
                display_metric_cards(
                    {
                        "Materias": summary["total_materias"],
                        "NRCs": summary["total_nrcs"],
                        "Profesores": summary["profesores_unicos"],
                        "Cupos Disponibles": summary["total_cupos"],
                    },
                    columns=4,
                )

                schedule = analyzer.get_conjunto_materias(conjunto)

                view_tabs = st.tabs(["📅 Calendario", "📊 Grupos", "📋 Tabla"])
                with view_tabs[0]:
                    display_calendar_view(schedule, title="", show_legend=True)
                with view_tabs[1]:
                    display_grupos_comparison(schedule, title="")
                with view_tabs[2]:
                    display_dataframe(schedule, height=500)
            else:
                st.warning(f"Conjunto '{conjunto}' no encontrado")


def render_nrc(data: ScrapperData):
    st.title("🔢 Consulta de NRC")
    analyzer = ScheduleAnalyzer(data)
    nrc = nrc_input("Ingresa el NRC", key="nrc_query")

    if nrc:
        info = analyzer.get_nrc_info(nrc)
        display_nrc_info(info)
    else:
        st.info("Ingresa un NRC para consultar")

        st.markdown("---")
        st.subheader("🔍 NRCs Disponibles")
        sample_nrcs = data.nrcs[:50]
        st.write(", ".join(str(n) for n in sample_nrcs) + "...")


def render_distribuciones(data: ScrapperData):
    st.title("📊 Distribuciones y Estadísticas")
    analyzer = DistributionAnalyzer(data)
    tabs = st.tabs(
        ["📍 Por Bloque", "⏰ Por Hora", "📁 Por Conjunto", "🎓 Modalidad", "🎯 Cupos", "🏆 Rankings"]
    )

    with tabs[0]:
        st.subheader("Distribución por Bloque")
        dist = analyzer.get_distribution_by_bloque()
        st.bar_chart(dist, x="nombre_bloque", y="clases", horizontal=True)
        display_dataframe(dist)

        st.markdown("---")
        bloque = bloque_selector(data.bloques, include_all=False, key="dist_bloque")
        if bloque:
            salones = analyzer.get_salones_by_bloque(bloque)
            display_dataframe(salones, title=f"Salones en {bloque}")

    with tabs[1]:
        st.subheader("Distribución por Hora")
        dist_hora = analyzer.get_distribution_by_hora()
        st.bar_chart(dist_hora, x="hora", y="clases")
        display_dataframe(dist_hora)

    with tabs[2]:
        st.subheader("Distribución por Código de Conjunto")
        dist_conjunto = analyzer.get_distribution_by_conjunto()
        st.bar_chart(dist_conjunto.head(20), x="codigo_conjunto", y="horarios")
        display_dataframe(dist_conjunto)

    with tabs[3]:
        st.subheader("Distribución por Modalidad")
        dist_mod = analyzer.get_distribution_by_modalidad()
        if dist_mod.empty:
            st.info("No hay columna de modalidad en los datos")
        else:
            st.bar_chart(dist_mod, x="modalidad", y="clases", horizontal=True)
            display_dataframe(dist_mod)

    with tabs[4]:
        st.subheader("Estadísticas de Cupos y Ocupación")
        cupos = analyzer.get_cupos_stats()
        total_mat = int(cupos["matriculados"].sum())
        total_cap = int(cupos["capacidad"].sum())
        tasa = (total_mat / total_cap * 100) if total_cap > 0 else 0
        display_metric_cards(
            {
                "Capacidad Total": f"{total_cap:,}",
                "Matriculados": f"{total_mat:,}",
                "Disponibles": f"{total_cap - total_mat:,}",
                "Ocupación Global": f"{tasa:.1f}%",
            },
            columns=4,
        )

        col_a, col_b = st.columns(2)

        with col_a:
            st.markdown("#### 🏫 Ocupación por Bloque")
            bloque_cupos = (
                data.df.drop_duplicates(subset=["nrc", "nombre_bloque"])
                .groupby("nombre_bloque")
                .agg(
                    matriculados=("matriculados", "sum"),
                    disponibles=("cupos", "sum"),
                )
                .reset_index()
            )
            bloque_cupos["capacidad"] = bloque_cupos["matriculados"] + bloque_cupos["disponibles"]
            bloque_cupos["ocupacion_%"] = (
                bloque_cupos["matriculados"] / bloque_cupos["capacidad"].replace(0, 1) * 100
            ).round(1)
            bloque_cupos = bloque_cupos.sort_values("ocupacion_%", ascending=False)
            st.bar_chart(bloque_cupos, x="nombre_bloque", y="ocupacion_%", horizontal=True)
            display_dataframe(
                bloque_cupos,
                column_config={
                    "ocupacion_%": st.column_config.ProgressColumn(
                        "Ocupación", format="%.0f%%", min_value=0, max_value=100
                    )
                },
            )

        with col_b:
            st.markdown("#### 📚 Materias con más cupos disponibles")
            mat_cupos = (
                data.df.drop_duplicates(subset="nrc")
                .groupby("nombre_materia")
                .agg(cupos_disponibles=("cupos", "sum"), grupos=("nrc", "count"))
                .reset_index()
                .nlargest(20, "cupos_disponibles")
            )
            st.bar_chart(mat_cupos, x="nombre_materia", y="cupos_disponibles", horizontal=True)
            display_dataframe(mat_cupos)

        st.markdown("---")
        st.markdown("#### Por Conjunto")
        display_dataframe(
            cupos,
            column_config={
                "tasa_ocupacion_%": st.column_config.ProgressColumn(
                    "Ocupación", format="%.0f%%", min_value=0, max_value=100
                ),
            },
        )

    with tabs[5]:
        st.subheader("🏆 Rankings")

        col1, col2 = st.columns(2)
        with col1:
            st.markdown("#### 👤 Top Profesores por Clases")
            top_prof = analyzer.get_top_profesores(15)
            st.bar_chart(top_prof, x="profesor", y="clases", horizontal=True)
            display_dataframe(top_prof)

        with col2:
            st.markdown("#### 📍 Top Salones por Uso")
            top_salon = analyzer.get_top_salones(15)
            st.bar_chart(top_salon, x="nombre_salon", y="clases", horizontal=True)
            display_dataframe(top_salon)

        st.markdown("---")
        col3, col4 = st.columns(2)
        with col3:
            st.markdown("#### 📚 Top Materias por Grupos (NRCs)")
            top_mat = (
                data.df.groupby("nombre_materia")
                .agg(nrcs=("nrc", "nunique"), clases=("nrc", "count"))
                .reset_index()
                .nlargest(15, "nrcs")
            )
            st.bar_chart(top_mat, x="nombre_materia", y="nrcs", horizontal=True)
            display_dataframe(top_mat)

        with col4:
            st.markdown("#### 📁 Top Conjuntos por Horarios")
            top_conj = analyzer.get_distribution_by_conjunto().head(15)
            st.bar_chart(top_conj, x="codigo_conjunto", y="horarios", horizontal=True)
            display_dataframe(top_conj)


def render_busqueda(data: ScrapperData):
    st.title("🔍 Búsqueda General")
    analyzer = ScheduleAnalyzer(data)

    col_q, col_in = st.columns([3, 1])
    with col_q:
        query = search_input("Buscar en todo", "Materia, profesor o salón...", key="global_search")
    with col_in:
        search_in = st.selectbox(
            "Buscar en",
            options=["all", "materias", "profesores", "salones"],
            format_func=lambda x: {
                "all": "🔎 Todo",
                "materias": "📚 Materias",
                "profesores": "👤 Profesores",
                "salones": "📍 Salones",
            }[x],
            key="search_in",
        )

    q_active = query and len(query) >= 2

    if q_active:
        results = analyzer.search_by_name(query, search_in)

        if not results:
            st.warning(f"No se encontraron resultados para '{query}'")
        else:
            total = sum(len(df) for df in results.values())
            st.success(f"**{total}** resultados en {len(results)} categoría(s)")

            for category, df in results.items():
                icon = {"materias": "📚", "profesores": "👤", "salones": "📍"}.get(category, "📋")
                with st.expander(f"{icon} {category.title()} — {len(df)} resultado(s)", expanded=True):
                    if category == "materias" and "nrc" in df.columns:
                        c1, c2, c3 = st.columns(3)
                        c1.metric("NRCs", df["nrc"].nunique())
                        if "cupos" in df.columns:
                            c2.metric("Cupos disponibles", int(df.groupby("nrc")["cupos"].first().sum()))
                        if "matriculados" in df.columns:
                            c3.metric("Matriculados", int(df.groupby("nrc")["matriculados"].first().sum()))
                    elif category == "profesores" and "profesor" in df.columns:
                        c1, c2 = st.columns(2)
                        c1.metric("Profesores únicos", df["profesor"].nunique())
                        c2.metric("Clases totales", len(df))
                    elif category == "salones" and "nombre_salon" in df.columns:
                        c1, c2 = st.columns(2)
                        c1.metric("Salones únicos", df["nombre_salon"].nunique())
                        c2.metric("Clases programadas", len(df))
                    display_dataframe(df, height=350)

        st.divider()

    # Sugerencias siempre visibles — filtradas por query cuando está activo.
    q_lower = query.lower() if q_active else None
    st.subheader("💡 " + (f"Sugerencias para «{query}»" if q_lower else "Sugerencias"))

    df = data.df

    def _filter(col: str, src: pd.DataFrame) -> pd.DataFrame:
        if q_lower:
            return src[src[col].str.contains(q_lower, case=False, na=False)]
        return src

    c1, c2, c3 = st.columns(3)

    with c1:
        st.markdown("**📚 Materias** — por grupos")
        mat_df = _filter("nombre_materia", df)
        top_mat = (
            mat_df.groupby("nombre_materia")
            .agg(grupos=("nrc", "nunique"), cupos=("cupos", lambda s: mat_df.loc[s.index].groupby(
                mat_df.loc[s.index, "nrc"])["cupos"].first().sum()))
            .reset_index()
            .nlargest(8, "grupos")
        )
        # ponytail: cupos inline agg es complicado con groupby anidado — calculamos por separado
        cupos_por_mat = (
            mat_df.drop_duplicates(subset=["nrc", "nombre_materia"])
            .groupby("nombre_materia")["cupos"]
            .sum()
            .rename("cupos_disponibles")
        )
        top_mat = (
            mat_df.groupby("nombre_materia")
            .agg(grupos=("nrc", "nunique"))
            .reset_index()
            .join(cupos_por_mat, on="nombre_materia")
            .nlargest(8, "grupos")
        )
        display_dataframe(top_mat)

    with c2:
        st.markdown("**👤 Profesores** — por clases")
        prof_df = _filter("profesor", df)
        top_prof = (
            prof_df.groupby("profesor")
            .agg(clases=("nrc", "count"), materias=("nombre_materia", "nunique"))
            .reset_index()
            .nlargest(8, "clases")
        )
        display_dataframe(top_prof)

    with c3:
        st.markdown("**📍 Salones** — por uso")
        sal_df = _filter("nombre_salon", df)
        top_sal = (
            sal_df.groupby(["nombre_salon", "nombre_bloque"])
            .agg(clases=("nrc", "count"))
            .reset_index()
            .nlargest(8, "clases")
        )
        display_dataframe(top_sal)


def run_app():
    st.set_page_config(**PAGE_CONFIG)

    init_session_state()
    _maybe_autoload_from_env()
    render_sidebar()

    if st.session_state.data is None:
        st.title("📊 DispoUn - Analizador de Horarios")
        st.markdown(
            """
            ## 👋 Bienvenido

            Esta herramienta permite analizar los datos extraídos por el scrapper
            sin necesidad de base de datos.

            ### 🚀 Para comenzar:
            1. **Sube un archivo** JSON del scrapper desde el sidebar
            2. O **selecciona** uno de los archivos recientes

            ### 📋 Funcionalidades disponibles:
            - 📍 **Disponibilidad**: Encuentra salones libres en horarios específicos
            - 👤 **Profesores**: Consulta horarios semanales de profesores
            - 📚 **Materias**: Busca horarios de materias y compara grupos
            - 🔢 **NRC**: Consulta información detallada de un NRC
            - 📊 **Distribuciones**: Estadísticas y rankings
            - 🔍 **Búsqueda**: Busca en todos los datos
            """
        )
        return

    data: ScrapperData = st.session_state.data

    page = st.sidebar.radio(
        "📑 Navegación",
        options=[
            "🏠 Inicio",
            "📍 Disponibilidad",
            "👤 Profesores",
            "📚 Materias",
            "🔢 NRC",
            "📊 Distribuciones",
            "🔍 Búsqueda",
        ],
    )

    if page == "🏠 Inicio":
        render_home(data)
    elif page == "📍 Disponibilidad":
        render_disponibilidad(data)
    elif page == "👤 Profesores":
        render_profesores(data)
    elif page == "📚 Materias":
        render_materias(data)
    elif page == "🔢 NRC":
        render_nrc(data)
    elif page == "📊 Distribuciones":
        render_distribuciones(data)
    elif page == "🔍 Búsqueda":
        render_busqueda(data)


if __name__ == "__main__":
    run_app()
