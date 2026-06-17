"""
Aplicación principal de Streamlit para análisis de datos del scrapper.

Interfaz gráfica para visualizar horarios, disponibilidad y distribuciones
sin necesidad de base de datos.
"""

import os

import pandas as pd
import streamlit as st

from ..infra.paths import default_runs_dir
from .analyzers import AvailabilityAnalyzer, DistributionAnalyzer, ScheduleAnalyzer
from .components.displays import (
    display_dataframe,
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
            "Cupos Totales": f"{stats['cupos_totales']:,}",
            "Matriculados": f"{stats['matriculados_totales']:,}",
        },
        columns=4,
    )

    st.markdown("---")

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("📊 Por Bloque")
        dist_bloque = analyzer.get_distribution_by_bloque()
        display_dataframe(dist_bloque.head(10), height=300)

    with col2:
        st.subheader("📅 Por Día")
        dist_dia = analyzer.get_distribution_by_dia()
        display_dataframe(dist_dia, height=300)

    st.markdown("---")

    st.subheader("🗓️ Mapa de Calor: Clases por Día y Hora")
    heatmap_data = analyzer.get_heatmap_data()
    display_heatmap(heatmap_data, title="")


# Diccionario para mapeo de días
DIAS_NOMBRES = {
    "L": "Lunes",
    "M": "Martes",
    "X": "Miércoles",
    "J": "Jueves",
    "V": "Viernes",
    "S": "Sábado",
    "D": "Domingo",
}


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
        display_dataframe(summary, title="Porcentaje de Ocupación")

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

                view_tabs = st.tabs(["📅 Calendario", "📊 Tabla"])
                with view_tabs[0]:
                    from .components import display_calendar_view

                    display_calendar_view(schedule, title="", show_legend=True)
                with view_tabs[1]:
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

                    view_tabs = st.tabs(["📅 Calendario", "📊 Tabla"])
                    with view_tabs[0]:
                        from .components import display_calendar_view

                        display_calendar_view(schedule, title="", show_legend=True)
                    with view_tabs[1]:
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
                from .components import display_calendar_view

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
                        "Cupos": summary["total_cupos"],
                    },
                    columns=4,
                )

                schedule = analyzer.get_conjunto_materias(conjunto)

                view_tabs = st.tabs(["📅 Calendario", "📊 Tabla"])
                with view_tabs[0]:
                    from .components import display_calendar_view

                    display_calendar_view(schedule, title="", show_legend=True)
                with view_tabs[1]:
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
    tabs = st.tabs(["📍 Por Bloque", "⏰ Por Hora", "📁 Por Conjunto", "🎯 Cupos", "🏆 Rankings"])

    with tabs[0]:
        st.subheader("Distribución por Bloque")
        dist = analyzer.get_distribution_by_bloque()
        display_dataframe(dist)

        st.markdown("---")
        bloque = bloque_selector(data.bloques, include_all=False, key="dist_bloque")
        if bloque:
            salones = analyzer.get_salones_by_bloque(bloque)
            display_dataframe(salones, title=f"Salones en {bloque}")

    with tabs[1]:
        st.subheader("Distribución por Hora")
        dist_hora = analyzer.get_distribution_by_hora()
        display_dataframe(dist_hora)
        st.bar_chart(dist_hora.set_index("hora")["clases"])

    with tabs[2]:
        st.subheader("Distribución por Código de Conjunto")
        dist_conjunto = analyzer.get_distribution_by_conjunto()
        display_dataframe(dist_conjunto)

    with tabs[3]:
        st.subheader("Estadísticas de Cupos y Ocupación")
        cupos = analyzer.get_cupos_stats()
        display_dataframe(cupos)

        total_cupos = cupos["cupos_totales"].sum()
        total_mat = cupos["matriculados_totales"].sum()
        tasa = (total_mat / total_cupos * 100) if total_cupos > 0 else 0
        st.metric("Tasa de Ocupación Global", f"{tasa:.1f}%")

    with tabs[4]:
        st.subheader("🏆 Rankings")

        col1, col2 = st.columns(2)

        with col1:
            st.markdown("### Top Profesores")
            top_prof = analyzer.get_top_profesores(10)
            display_dataframe(top_prof)

        with col2:
            st.markdown("### Top Salones")
            top_salon = analyzer.get_top_salones(10)
            display_dataframe(top_salon)


def render_busqueda(data: ScrapperData):
    st.title("🔍 Búsqueda General")
    analyzer = ScheduleAnalyzer(data)

    query = search_input("Buscar en todo", "Materia, profesor o salón...", key="global_search")

    search_in = st.radio(
        "Buscar en:",
        options=["all", "materias", "profesores", "salones"],
        format_func=lambda x: {
            "all": "🔎 Todo",
            "materias": "📚 Materias",
            "profesores": "👤 Profesores",
            "salones": "📍 Salones",
        }[x],
        horizontal=True,
    )

    if query and len(query) >= 2:
        results = analyzer.search_by_name(query, search_in)

        if not results:
            st.warning(f"No se encontraron resultados para '{query}'")
        else:
            for category, df in results.items():
                with st.expander(f"📋 {category.title()} ({len(df)} resultados)", expanded=True):
                    display_dataframe(df)
    else:
        st.info("Escribe al menos 2 caracteres para buscar")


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
