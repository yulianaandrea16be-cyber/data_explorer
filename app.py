from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st


st.set_page_config(
    page_title="Explorador automático de datos",
    page_icon="📊",
    layout="wide",
)

DATE_NAME_HINTS = ("fecha", "date")
MAX_CATEGORIES_CHART = 30


@st.cache_data(show_spinner="Leyendo el archivo...")
def read_dataset(file_bytes: bytes, file_name: str) -> pd.DataFrame:
    """Lee un archivo cargado y devuelve un DataFrame normalizado."""
    extension = Path(file_name).suffix.lower()
    buffer = BytesIO(file_bytes)

    if extension == ".csv":
        last_error: Exception | None = None
        for encoding in ("utf-8-sig", "utf-8", "latin-1"):
            try:
                buffer.seek(0)
                frame = pd.read_csv(buffer, encoding=encoding, sep=None, engine="python")
                break
            except Exception as error:
                last_error = error
        else:
            raise ValueError(f"No fue posible interpretar el CSV: {last_error}")
    elif extension == ".xlsx":
        frame = pd.read_excel(buffer, engine="openpyxl")
    elif extension == ".xls":
        frame = pd.read_excel(buffer, engine="xlrd")
    else:
        raise ValueError("Formato no admitido. Use CSV, XLSX o XLS.")

    frame.columns = [str(column).strip() for column in frame.columns]
    duplicated_names = frame.columns[frame.columns.duplicated()].tolist()
    if duplicated_names:
        raise ValueError(
            "Existen nombres de columnas duplicados después de quitar espacios: "
            + ", ".join(map(str, duplicated_names))
        )

    for column in frame.columns:
        normalized_name = column.casefold()
        if any(hint in normalized_name for hint in DATE_NAME_HINTS):
            converted = pd.to_datetime(frame[column], errors="coerce")
            original_non_null = int(frame[column].notna().sum())
            converted_non_null = int(converted.notna().sum())
            if original_non_null == 0 or converted_non_null / original_non_null >= 0.60:
                frame[column] = converted
    return frame


def analytical_type(series: pd.Series) -> str:
    """Interpreta el tipo técnico de Pandas como un tipo analítico."""
    if pd.api.types.is_bool_dtype(series):
        return "Booleana"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "Fecha/hora"
    if pd.api.types.is_numeric_dtype(series):
        return "Numérica"
    if isinstance(series.dtype, pd.CategoricalDtype):
        return "Categórica"

    non_null = series.dropna()
    unique_count = int(non_null.nunique())
    threshold = max(20, int(len(non_null) * 0.20))
    return "Categórica" if unique_count <= threshold else "Texto"


def columns_by_type(frame: pd.DataFrame) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {
        "Numérica": [], "Categórica": [], "Texto": [],
        "Booleana": [], "Fecha/hora": []
    }
    for column in frame.columns:
        result[analytical_type(frame[column])].append(column)
    return result


def type_summary(frame: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Variable": frame.columns,
            "Tipo de dato Pandas": [str(frame[c].dtype) for c in frame.columns],
            "Tipo analítico": [analytical_type(frame[c]) for c in frame.columns],
            "Valores no nulos": [int(frame[c].notna().sum()) for c in frame.columns],
            "Valores únicos": [int(frame[c].nunique(dropna=True)) for c in frame.columns],
        }
    )


def missing_summary(frame: pd.DataFrame) -> pd.DataFrame:
    missing = frame.isna().sum()
    denominator = len(frame)
    percentage = missing.div(denominator).mul(100) if denominator else missing.astype(float)
    return (
        pd.DataFrame(
            {"Variable": frame.columns,
             "Valores faltantes": missing.values.astype(int),
             "Porcentaje faltante": percentage.values}
        )
        .sort_values("Valores faltantes", ascending=False)
        .reset_index(drop=True)
    )


def csv_bytes(frame: pd.DataFrame) -> bytes:
    return frame.to_csv(index=False).encode("utf-8-sig")


def apply_filters(frame: pd.DataFrame, groups: dict[str, list[str]]) -> pd.DataFrame:
    """Construye filtros laterales y conserva nulos en fecha y números."""
    filtered = frame.copy()
    st.sidebar.divider()
    st.sidebar.subheader("Filtros interactivos")

    if groups["Fecha/hora"]:
        with st.sidebar.expander("Filtros por fecha"):
            selected_dates = st.multiselect(
                "Variables de fecha", groups["Fecha/hora"], key="date_filter_columns"
            )
            for column in selected_dates:
                valid = frame[column].dropna()
                if valid.empty:
                    st.info(f"{column}: no tiene fechas válidas.")
                    continue
                minimum, maximum = valid.min().date(), valid.max().date()
                chosen = st.date_input(
                    f"Rango de {column}", value=(minimum, maximum),
                    min_value=minimum, max_value=maximum, key=f"date_{column}"
                )
                if isinstance(chosen, (tuple, list)) and len(chosen) == 2:
                    start, end = pd.Timestamp(chosen[0]), pd.Timestamp(chosen[1])
                    mask = filtered[column].isna() | filtered[column].between(start, end)
                    filtered = filtered.loc[mask]

    categorical_options = groups["Categórica"] + groups["Booleana"]
    if categorical_options:
        with st.sidebar.expander("Filtros categóricos"):
            selected_categories = st.multiselect(
                "Variables categóricas", categorical_options,
                key="category_filter_columns"
            )
            for column in selected_categories:
                available = frame[column].dropna().unique().tolist()
                available = sorted(available, key=lambda value: str(value))
                chosen = st.multiselect(
                    f"Categorías de {column}", available, default=available,
                    key=f"cat_{column}"
                )
                filtered = filtered.loc[filtered[column].isin(chosen)]

    if groups["Numérica"]:
        with st.sidebar.expander("Filtros numéricos"):
            selected_numbers = st.multiselect(
                "Variables numéricas", groups["Numérica"], key="number_filter_columns"
            )
            for column in selected_numbers:
                valid = frame[column].replace([np.inf, -np.inf], np.nan).dropna()
                if valid.empty:
                    st.info(f"{column}: no tiene valores numéricos finitos.")
                    continue
                minimum, maximum = float(valid.min()), float(valid.max())
                if minimum == maximum:
                    st.caption(f"{column}: valor constante ({minimum:g}).")
                    continue
                chosen_min, chosen_max = st.slider(
                    f"Rango de {column}", min_value=minimum, max_value=maximum,
                    value=(minimum, maximum), key=f"num_{column}"
                )
                mask = filtered[column].isna() | filtered[column].between(chosen_min, chosen_max)
                filtered = filtered.loc[mask]

    st.sidebar.metric("Registros después de filtros", len(filtered))
    return filtered


def descriptive_table(frame: pd.DataFrame, selection: str) -> pd.DataFrame:
    groups = columns_by_type(frame)
    numerical = groups["Numérica"]
    categorical = groups["Categórica"] + groups["Texto"] + groups["Booleana"]
    parts: list[pd.DataFrame] = []

    if selection in ("Todas las variables", "Solo variables numéricas") and numerical:
        numeric_stats = frame[numerical].describe().T.rename(
            columns={"count": "Conteo", "mean": "Media", "std": "Desviación estándar",
                     "min": "Mínimo", "25%": "Primer cuartil", "50%": "Mediana",
                     "75%": "Tercer cuartil", "max": "Máximo"}
        )
        numeric_stats.insert(0, "Tipo", "Numérica")
        parts.append(numeric_stats)

    if selection in ("Todas las variables", "Solo variables categóricas") and categorical:
        rows = []
        for column in categorical:
            series = frame[column].dropna()
            modes = series.mode()
            dominant = modes.iloc[0] if not modes.empty else np.nan
            frequency = int((series == dominant).sum()) if not modes.empty else 0
            rows.append({"Variable": column, "Tipo": "Categórica", "Conteo": len(series),
                         "Valores únicos": series.nunique(),
                         "Categoría más frecuente": dominant,
                         "Frecuencia dominante": frequency})
        parts.append(pd.DataFrame(rows).set_index("Variable"))

    if not parts:
        raise ValueError("El dataset no contiene variables del tipo seleccionado.")
    return pd.concat(parts, axis=0, sort=False)


def detect_outliers(frame: pd.DataFrame, variables: Iterable[str], factor: float) -> pd.DataFrame:
    detections: list[pd.DataFrame] = []
    for column in variables:
        valid = frame[column].replace([np.inf, -np.inf], np.nan).dropna()
        if valid.empty:
            continue
        q1, q3 = valid.quantile([0.25, 0.75])
        iqr = q3 - q1
        lower = q1 - factor * iqr
        upper = q3 + factor * iqr
        mask = frame[column].notna() & ((frame[column] < lower) | (frame[column] > upper))
        if mask.any():
            detected = frame.loc[mask].copy()
            detected.insert(0, "fila_original", detected.index)
            detected.insert(1, "variable_atipica", column)
            detected.insert(2, "limite_inferior", lower)
            detected.insert(3, "limite_superior", upper)
            detections.append(detected)
    if detections:
        return pd.concat(detections, ignore_index=True)
    return pd.DataFrame(columns=["fila_original", "variable_atipica",
                                 "limite_inferior", "limite_superior", *frame.columns])


def show_welcome() -> None:
    st.info("Cargue un archivo en la barra lateral para iniciar el análisis.")
    left, right = st.columns(2)
    with left:
        st.subheader("Formatos permitidos")
        st.markdown("- CSV\n- Excel XLSX\n- Excel XLS")
        st.subheader("Etapas")
        st.markdown("1. **Cargar** el archivo.\n2. **Explorar** los resultados.\n3. **Descargar** los datos filtrados y los atípicos.")
    with right:
        st.subheader("Análisis disponibles")
        st.markdown(
            "- Dimensiones, tipos e indicadores generales\n"
            "- Duplicados y valores faltantes\n"
            "- Estadísticas descriptivas y distribuciones\n"
            "- Correlaciones y valores atípicos por IQR\n"
            "- Filtros, tabla interactiva y descargas"
        )
    st.warning("No cargue información personal, confidencial o sensible.")


st.title("Explorador automático de datos")
st.write(
    "Cargue un conjunto de datos y obtenga automáticamente un análisis exploratorio "
    "interactivo, sin depender de archivos predeterminados."
)
st.sidebar.header("Carga del dataset")
uploaded_file = st.sidebar.file_uploader(
    "Seleccione un archivo", type=["csv", "xlsx", "xls"],
    help="Formatos admitidos: CSV, XLSX y XLS."
)

if uploaded_file is None:
    show_welcome()
    st.stop()

try:
    df = read_dataset(uploaded_file.getvalue(), uploaded_file.name)
except Exception as error:
    st.error(f"No fue posible procesar el archivo. Detalle: {error}")
    st.stop()

if df.empty or len(df.columns) == 0:
    st.warning("El archivo está vacío o no contiene una tabla utilizable.")
    st.stop()

st.sidebar.success(f"Archivo cargado: {uploaded_file.name}")
original_groups = columns_by_type(df)
filtered_df = apply_filters(df, original_groups)

if filtered_df.empty:
    st.warning("Los filtros no producen registros. Ajuste los filtros para continuar.")
    st.stop()

current_groups = columns_by_type(filtered_df)
rows, columns = filtered_df.shape
duplicates_count = int(filtered_df.duplicated().sum())
missing_cells = int(filtered_df.isna().sum().sum())

metric_columns = st.columns(4)
metric_columns[0].metric("Filas", f"{rows:,}")
metric_columns[1].metric("Columnas", f"{columns:,}")
metric_columns[2].metric("Duplicados completos", f"{duplicates_count:,}")
metric_columns[3].metric("Celdas faltantes", f"{missing_cells:,}")

st.caption(
    f"Archivo: **{uploaded_file.name}** | Dimensiones filtradas: "
    f"**{df.shape[0]:,} → {rows:,} filas** × **{columns:,} columnas**"
)
st.download_button(
    "Descargar datos filtrados", data=csv_bytes(filtered_df),
    file_name="datos_filtrados.csv", mime="text/csv", type="primary"
)

tabs = st.tabs([
    "Resumen y tipos", "Calidad de datos", "Estadísticas", "Distribuciones",
    "Correlaciones", "Valores atípicos", "Tabla ordenable"
])

with tabs[0]:
    st.subheader("Dimensiones y tipos de variables")
    left, middle, right = st.columns(3)
    left.metric("Filas", rows)
    middle.metric("Columnas", columns)
    right.markdown(f"**Archivo cargado**  \n{uploaded_file.name}")
    st.dataframe(type_summary(filtered_df), use_container_width=True, hide_index=True)

with tabs[1]:
    st.subheader("Registros duplicados")
    duplicate_rows = filtered_df.loc[filtered_df.duplicated(keep=False)]
    if duplicate_rows.empty:
        st.success("No se encontraron registros completamente duplicados.")
    else:
        st.warning(f"Se encontraron {duplicates_count} duplicados posteriores a la primera aparición.")
        st.dataframe(duplicate_rows, use_container_width=True)

    st.subheader("Valores faltantes")
    missing = missing_summary(filtered_df)
    st.dataframe(
        missing.style.format({"Porcentaje faltante": "{:.2f}%"}),
        use_container_width=True, hide_index=True
    )
    chart = px.bar(
        missing, x="Variable", y="Porcentaje faltante",
        title="Porcentaje de valores faltantes por variable",
        labels={"Porcentaje faltante": "Porcentaje (%)"}
    )
    st.plotly_chart(chart, use_container_width=True)

with tabs[2]:
    st.subheader("Estadísticas descriptivas")
    selection = st.radio(
        "Variables a resumir",
        ["Todas las variables", "Solo variables numéricas", "Solo variables categóricas"],
        horizontal=True
    )
    try:
        stats = descriptive_table(filtered_df, selection)
        st.dataframe(stats, use_container_width=True)
    except Exception as error:
        st.info(str(error))

with tabs[3]:
    st.subheader("Distribuciones")
    distribution_column = st.selectbox("Seleccione una variable", filtered_df.columns)
    kind = analytical_type(filtered_df[distribution_column])
    if kind == "Numérica":
        bins = st.slider("Número de intervalos", 5, 100, 30)
        histogram = px.histogram(
            filtered_df, x=distribution_column, nbins=bins,
            title=f"Histograma de {distribution_column}"
        )
        st.plotly_chart(histogram, use_container_width=True)
        group_options = ["Sin agrupación"] + current_groups["Categórica"] + current_groups["Booleana"]
        box_group = st.selectbox("Agrupar diagrama de caja por", group_options)
        box = px.box(
            filtered_df, x=None if box_group == "Sin agrupación" else box_group,
            y=distribution_column, points="outliers",
            title=f"Diagrama de caja de {distribution_column}"
        )
        st.plotly_chart(box, use_container_width=True)
    elif kind in ("Categórica", "Texto", "Booleana"):
        labels = filtered_df[distribution_column].astype("string").fillna("(Faltante)")
        frequencies = labels.value_counts(dropna=False).head(MAX_CATEGORIES_CHART).rename_axis("Categoría").reset_index(name="Frecuencia")
        if labels.nunique(dropna=False) > MAX_CATEGORIES_CHART:
            st.info("Se muestran las 30 categorías más frecuentes.")
        bar = px.bar(
            frequencies, x="Categoría", y="Frecuencia",
            title=f"Frecuencias de {distribution_column}"
        )
        st.plotly_chart(bar, use_container_width=True)
    else:
        st.info("Para variables de fecha/hora use los filtros temporales de la barra lateral.")

with tabs[4]:
    st.subheader("Correlaciones")
    numeric_columns = current_groups["Numérica"]
    if len(numeric_columns) < 2:
        st.info("Se necesitan al menos dos variables numéricas para calcular correlaciones.")
    else:
        selected_corr = st.multiselect(
            "Variables incluidas", numeric_columns, default=numeric_columns
        )
        method_label = st.selectbox("Método", ["Pearson", "Spearman", "Kendall"])
        if len(selected_corr) < 2:
            st.warning("Seleccione al menos dos variables numéricas.")
        else:
            correlation = filtered_df[selected_corr].corr(method=method_label.lower())
            heatmap = go.Figure(
                data=go.Heatmap(
                    z=correlation.values, x=correlation.columns, y=correlation.index,
                    zmin=-1, zmax=1, colorscale="RdBu", reversescale=True,
                    text=np.round(correlation.values, 2), texttemplate="%{text}",
                    colorbar={"title": "Correlación"}
                )
            )
            heatmap.update_layout(title=f"Matriz de correlación de {method_label}")
            st.plotly_chart(heatmap, use_container_width=True)
            st.dataframe(correlation.style.format("{:.3f}"), use_container_width=True)
            st.caption("Una correlación no implica causalidad.")

with tabs[5]:
    st.subheader("Detección de valores atípicos por rango intercuartílico")
    numeric_columns = current_groups["Numérica"]
    if not numeric_columns:
        st.info("El dataset filtrado no contiene variables numéricas.")
        outliers = pd.DataFrame()
    else:
        selected_outlier_columns = st.multiselect(
            "Variables numéricas", numeric_columns, default=numeric_columns
        )
        factor = st.slider("Factor IQR", 1.0, 3.0, 1.5, 0.1)
        outliers = detect_outliers(filtered_df, selected_outlier_columns, factor)
        st.metric("Detecciones", len(outliers))
        if outliers.empty:
            st.success("No se detectaron valores atípicos con la configuración actual.")
        else:
            counts = outliers["variable_atipica"].value_counts().rename_axis("Variable").reset_index(name="Atípicos")
            outlier_chart = px.bar(
                counts, x="Variable", y="Atípicos",
                title="Cantidad de valores atípicos por variable"
            )
            st.plotly_chart(outlier_chart, use_container_width=True)
            st.dataframe(outliers, use_container_width=True, hide_index=True)
        st.download_button(
            "Descargar valores atípicos", data=csv_bytes(outliers),
            file_name="valores_atipicos.csv", mime="text/csv",
            disabled=outliers.empty
        )
        st.caption("Un valor atípico no necesariamente representa un error.")

with tabs[6]:
    st.subheader("Tabla interactiva y ordenable")
    visible_columns = st.multiselect(
        "Seleccione las columnas visibles", filtered_df.columns,
        default=filtered_df.columns.tolist()
    )
    if not visible_columns:
        st.info("Seleccione al menos una columna para mostrar la tabla.")
    else:
        st.dataframe(
            filtered_df[visible_columns], use_container_width=True,
            hide_index=True, height=520
        )

st.divider()
st.warning(
    "Tratamiento responsable: los datos se procesan durante la sesión de la aplicación. "
    "Evite cargar información personal, confidencial o sensible. Este análisis exploratorio "
    "no reemplaza la interpretación experta. Una correlación no implica causalidad y un "
    "valor atípico no necesariamente representa un error."
)
