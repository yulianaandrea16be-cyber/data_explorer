Explorador automático de datos
Aplicación web en Streamlit para cargar archivos tabulares y ejecutar automáticamente un análisis exploratorio de datos. No utiliza datasets predeterminados, rutas fijas, claves ni almacenamiento permanente.
Funcionalidades
Carga de archivos desde el navegador.
Reconocimiento orientativo de columnas de fecha por su nombre.
Filtros por fecha, categorías y rangos numéricos.
Indicadores de filas, columnas, duplicados y celdas faltantes.
Resumen de tipos técnicos y analíticos.
Detección y detalle de duplicados completos.
Análisis y gráfico interactivo de valores faltantes.
Estadísticas descriptivas numéricas y categóricas.
Histogramas, diagramas de caja y frecuencias categóricas.
Correlaciones de Pearson, Spearman y Kendall.
Detección de valores atípicos mediante IQR configurable.
Tabla interactiva, ordenable y con selección de columnas.
Descarga en CSV UTF-8 con BOM de datos filtrados y atípicos.
Formatos admitidos
`.csv`
`.xlsx`, leído con `openpyxl`
`.xls`, leído con `xlrd`
Para CSV, la aplicación intenta las codificaciones UTF-8 con BOM, UTF-8 y Latin-1. La detección automática del separador puede no resolver archivos con estructuras inusuales.
Estructura del repositorio
```text
explorador-automatico-datos/
├── app.py
├── requirements.txt
└── README.md
```
No se incluye ningún dataset.
Instalación
Se recomienda Python 3.12.
```bash
python -m venv .venv
```
Activación en Windows PowerShell:
```powershell
.venv\Scripts\Activate.ps1
```
Activación en macOS o Linux:
```bash
source .venv/bin/activate
```
Instale las dependencias:
```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```
Ejecución local
```bash
streamlit run app.py
```
Abra la dirección local mostrada por Streamlit, normalmente `http://localhost:8501`.
Despliegue en Streamlit Community Cloud
Cree un repositorio en GitHub.
Suba `app.py`, `requirements.txt` y `README.md` a la raíz.
Inicie sesión en Streamlit Community Cloud con GitHub.
Seleccione Create app.
Elija el repositorio, la rama y `app.py` como archivo de entrada.
En configuración avanzada, use una versión de Python compatible, preferiblemente Python 3.12.
Seleccione Deploy.
La aplicación no requiere secretos.
Privacidad y tratamiento responsable
Los archivos se procesan en memoria durante la sesión. Evite cargar datos personales, confidenciales o sensibles. El análisis exploratorio no reemplaza la interpretación experta. Una correlación no implica causalidad y un valor atípico no necesariamente es un error.
Limitaciones conocidas
Solo se analiza la primera hoja de un archivo Excel.
Los CSV con separadores, codificaciones o filas irregulares pueden requerir normalización previa.
Las columnas de fecha se intentan reconocer cuando su nombre contiene `fecha` o `date`; una conversión se acepta si al menos el 60 % de sus valores no nulos puede interpretarse como fecha.
Las columnas de texto se consideran categóricas cuando su cardinalidad es relativamente baja.
Los archivos muy grandes pueden superar la memoria o el límite de carga configurado en Streamlit.
Kendall puede ser lento con datasets grandes.
Los filtros categóricos con muchísimos valores únicos pueden resultar poco prácticos.
Los valores infinitos no se incluyen en el cálculo de límites IQR.
Solución de problemas
Falta `openpyxl` o `xlrd`: ejecute de nuevo `pip install -r requirements.txt` y reinicie la aplicación.
El archivo no se lee: verifique extensión, codificación, separador y que no esté dañado.
Columnas duplicadas: renombre encabezados repetidos, especialmente los que quedan iguales al quitar espacios.
Despliegue fallido: confirme que `requirements.txt` esté escrito exactamente así y ubicado en la raíz.
Sin resultados tras filtrar: amplíe o restablezca los filtros laterales.
