# ==========================================================
# GEO ASG MX(Edición Web Móvil)  ==========================================================

import os
import io
import streamlit as st
import pandas as pd
import geopandas as gpd
from shapely.geometry import Point
from geopy.geocoders import Nominatim
from geopy.extra.rate_limiter import RateLimiter
import numpy as np
from scipy.spatial.distance import cdist

# Configuración de la página en Streamlit
st.set_page_config(
    page_title="GEO ASG MX",
    page_icon="📍",
    layout="centered",
    initial_sidebar_state="collapsed"
)

# Estilos personalizados para celulares
st.markdown("""
    <style>
    .main {
        background-color: #1e1e1e;
        color: #ffffff;
    }
    div.stButton > button:first-child {
        background-color: #1565c0;
        color: white;
        font-weight: bold;
        border-radius: 8px;
        border: none;
        width: 100%;
        height: 45px;
    }
    div.stButton > button:first-child:hover {
        background-color: #1e88e5;
    }
    </style>
""", unsafe_allow_html=True)

# ==========================================================
# CANDADO DE SEGURIDAD INTERNO
# ==========================================================
if "auth" in st.secrets:
    password_correct = False
    if "password" not in st.session_state:
        st.session_state["password"] = ""
        
    def check_password():
        if st.session_state["password"] == st.secrets["auth"]["password"]:
            st.session_state["password_correct"] = True
            del st.session_state["password"]  # Limpiar contraseña
        else:
            st.session_state["password_correct"] = False

    if "password_correct" not in st.session_state:
        st.text_input("Introduce la contraseña de acceso para la operación:", type="password", key="password", on_change=check_password)
        st.stop()
    elif not st.session_state["password_correct"]:
        st.text_input("Contraseña incorrecta. Intenta de nuevo:", type="password", key="password", on_change=check_password)
        st.error("🔒 Acceso denegado.")
        st.stop()
# ==========================================================

st.title("🗺️ GEO ASG MX")
st.subheader("Sistema de Logística y Enrutamiento Móvil")
st.write("Optimiza tus rutas de trabajo en campo directo desde tu celular.")

# Crear las pestañas en la interfaz web
tab1, tab2, tab3 = st.tabs(["📍 Optimizador de Rutas", "🌐 Geocodificación Web", "🗺️ Cruce INEGI"])

# ==========================================================
# PESTAÑA 1: OPTIMIZADOR DE RUTAS
# ==========================================================
with tab1:
    st.header("📍 Optimizador de Rutas")
    st.write("Genera tu secuencia de visitas y obtén los enlaces para tu Google Maps.")
    
    dir_salida = st.text_input("Dirección de Salida (Inicio):", value="Mixcoac, Ciudad de México")
    dir_llegada = st.text_input("Dirección de Llegada (Fin):", value="Mixcoac, Ciudad de México")
    
    archivo_rutas = st.file_uploader("Cargar Excel con Coordenadas de Clientes (columnas LAT y LON):", type=["xlsx", "xls"], key="rutas_upload")
    
    if archivo_rutas is not None:
        if st.button("🚀 Calcular Ruta Óptima y Crear Enlaces"):
            with st.spinner("Calculando logística y enrutamiento..."):
                try:
                    geolocator = Nominatim(user_agent="geo_ai_mx_v521_web")
                    
                    loc_salida = geolocator.geocode(dir_salida)
                    if not loc_salida:
                        st.error("No se pudo encontrar la dirección de salida en el mapa.")
                    else:
                        lat_orig, lon_orig = loc_salida.latitude, loc_salida.longitude
                        punto_inicio = np.array([lat_orig, lon_orig])
                        
                        loc_llegada = geolocator.geocode(dir_llegada)
                        if not loc_llegada:
                            st.error("No se pudo encontrar la dirección de llegada en el mapa.")
                        else:
                            lat_fin, lon_fin = loc_llegada.latitude, loc_llegada.longitude
                            
                            df = pd.read_excel(archivo_rutas)
                            columnas_dict = {c.upper().strip(): c for c in df.columns}
                            lat_col = next((columnas_dict[c] for c in ["LAT", "LATITUD", "Y"] if c in columnas_dict), None)
                            lon_col = next((columnas_dict[c] for c in ["LON", "LONG", "LONGITUD", "X"] if c in columnas_dict), None)

                            if not lat_col or not lon_col:
                                st.error("Faltan columnas de Latitud/Longitud en el Excel cargado.")
                            else:
                                df[lat_col] = pd.to_numeric(df[lat_col], errors="coerce")
                                df[lon_col] = pd.to_numeric(df[lon_col], errors="coerce")
                                df = df.dropna(subset=[lat_col, lon_col]).copy()

                                coordenadas_clientes = df[[lat_col, lon_col]].values
                                puntos_totales = np.vstack([punto_inicio, coordenadas_clientes])
                                
                                matriz_dist = cdist(puntos_totales, puntos_totales, metric='euclidean')
                                visitados = [0]
                                actual = 0
                                total_puntos = len(puntos_totales)

                                while len(visitados) < total_puntos:
                                    distancias_actuales = matriz_dist[actual]
                                    ordenados = np.argsort(distancias_actuales)
                                    for siguiente in ordenados:
                                        if siguiente not in visitados:
                                            visitados.append(siguiente)
                                            actual = siguiente
                                            break

                                orden_clientes = [v - 1 for v in visitados if v != 0]
                                df_ordenado = df.iloc[orden_clientes].copy()
                                df_ordenado.insert(0, "SECUENCIA_VISITA", range(1, len(df_ordenado) + 1))
                                
                                registros_ruta = df_ordenado.to_dict('records')
                                total_clientes = len(registros_ruta)
                                tamano_bloque = 9
                                bloques_totales = (total_clientes + tamano_bloque - 1) // tamano_bloque
                                
                                links_botones = []
                                for n_bloque in range(bloques_totales):
                                    inicio_idx = n_bloque * tamano_bloque
                                    fin_idx = min(inicio_idx + tamano_bloque, total_clientes)
                                    clientes_bloque = registros_ruta[inicio_idx:fin_idx]
                                    
                                    if n_bloque == 0:
                                        b_salida_lat, b_salida_lon = lat_orig, lon_orig
                                    else:
                                        u_anterior = registros_ruta[inicio_idx - 1]
                                        b_salida_lat, b_salida_lon = u_anterior[lat_col], u_anterior[lon_col]
                                    
                                    if n_bloque == bloques_totales - 1:
                                        b_llegada_lat, b_llegada_lon = lat_fin, lon_fin
                                    else:
                                        b_llegada_lat, b_llegada_lon = clientes_bloque[-1][lat_col], clientes_bloque[-1][lon_col]
                                    
                                    paradas_str = "/".join([f"{c[lat_col]},{c[lon_col]}" for c in clientes_bloque])
                                    url_bloque = f"https://www.google.com/maps/dir/{b_salida_lat},{b_salida_lon}/{paradas_str}/{b_llegada_lat},{b_llegada_lon}"
                                    
                                    df_ordenado[f"LINK_RUTA_BLOQUE_{n_bloque + 1}"] = url_bloque
                                    links_botones.append((f"Navegar Bloque {n_bloque + 1}", url_bloque))

                                df_ordenado["LINK_PUNTO_INDIVIDUAL"] = df_ordenado.apply(lambda r: f"https://www.google.com/maps/search/?api=1&query={r[lat_col]},{r[lon_col]}", axis=1)

                                st.success("¡Optimización Calculada!")
                                
                                st.write("### 🚗 Enlaces de Navegación Directa:")
                                for titulo, link in links_botones:
                                    st.link_button(titulo, link)

                                st.write("### 📥 Descargar Informe Ordenado:")
                                buffer = io.BytesIO()
                                with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
                                    df_ordenado.to_excel(writer, index=False, sheet_name='Ruta_Optimizada')
                                    
                                st.download_button(
                                    label="⬇️ Descargar Excel de Ruta",
                                    data=buffer.getvalue(),
                                    file_name="RUTA_OPTIMIZADA_MOVIL.xlsx",
                                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                                )
                except Exception as e:
                    st.error(f"Error en el procesamiento: {e}")

# ==========================================================
# PESTAÑA 2: GEOCODIFICACIÓN WEB
# ==========================================================
with tab2:
    st.header("🌐 Geocodificación Web")
    modo = st.radio("Modo de conversión:", ["Dirección escrito ➔ Coordenadas", "Coordenadas ➔ Dirección exacta"], key="modo_web")
    archivo_geo = st.file_uploader("Cargar Excel para Conversión:", type=["xlsx", "xls"], key="geo_upload")
    
    if archivo_geo is not None:
        if st.button("🚀 Iniciar Conversión por Internet"):
            with st.spinner("Consultando servidores públicos..."):
                try:
                    df = pd.read_excel(archivo_geo)
                    geolocator = Nominatim(user_agent="geo_ai_mx_v521_web_converter")
                    geocode_service = RateLimiter(geolocator.geocode, min_delay_seconds=1.1)
                    reverse_service = RateLimiter(geolocator.reverse, min_delay_seconds=1.1)
                    total = len(df)

                    if modo == "Dirección escrito ➔ Coordenadas":
                        columnas_dict = {c.upper().strip(): c for c in df.columns}
                        dir_col = next((columnas_dict[c] for c in ["DIRECCION", "DOMICILIO", "CALLE"] if c in columnas_dict), None)
                        if not dir_col:
                            st.error("No se encontró columna 'DIRECCION' o 'DOMICILIO' en el archivo.")
                        else:
                            df["LATITUD_WEB"] = None; df["LONGITUD_WEB"] = None
                            progreso_bar = st.progress(0)
                            for idx, f in enumerate(df.index):
                                loc = geocode_service(str(df.at[f, dir_col]))
                                if loc: 
                                    df.at[f, "LATITUD_WEB"] = loc.latitude
                                    df.at[f, "LONGITUD_WEB"] = loc.longitude
                                progreso_bar.progress(int(((idx+1)/total)*100))
                                
                            st.success("¡Conversión Terminada!")
                            buffer = io.BytesIO()
                            with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
                                df.to_excel(writer, index=False)
                            st.download_button("⬇️ Descargar Resultado", data=buffer.getvalue(), file_name="RESULTADO_WEB_CONVERTIDO.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
                    else:
                        columnas_dict = {c.upper().strip(): c for c in df.columns}
                        lat_col = next((columnas_dict[c] for c in ["LAT", "LATITUD", "Y"] if c in columnas_dict), None)
                        lon_col = next((columnas_dict[c] for c in ["LON", "LONG", "LONGITUD", "X"] if c in columnas_dict), None)
                        
                        if not lat_col or not lon_col:
                            st.error("Faltan columnas de Latitud ('LAT') o Longitud ('LON') en tu Excel.")
                        else:
                            df[lat_col] = pd.to_numeric(df[lat_col], errors="coerce")
                            df[lon_col] = pd.to_numeric(df[lon_col], errors="coerce")
                            
                            df["DIRECCION_EXACTA_WEB"] = None
                            progreso_bar = st.progress(0)
                            for idx, f in enumerate(df.index):
                                lat_val = df.at[f, lat_col]
                                lon_val = df.at[f, lon_col]
                                
                                if pd.notna(lat_val) and pd.notna(lon_val):
                                    loc = reverse_service((lat_val, lon_val))
                                    if loc: 
                                        df.at[f, "DIRECCION_EXACTA_WEB"] = loc.address
                                progreso_bar.progress(int(((idx+1)/total)*100))

                            st.success("¡Conversión Terminada!")
                            buffer = io.BytesIO()
                            with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
                                df.to_excel(writer, index=False)
                            st.download_button("⬇️ Descargar Resultado", data=buffer.getvalue(), file_name="RESULTADO_WEB_CONVERTIDO.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
                except Exception as e:
                    st.error(f"Error: {e}")

# ==========================================================
# PESTAÑA 3: CRUCE ESPACIAL OFFLINE (INEGI)
# ==========================================================
with tab3:
    st.header("🗺️ Cruce Espacial (INEGI)")
    st.info("Esta pestaña requiere cargar el Shapefile comprimido en formato .zip")
    
    excel_inegi = st.file_uploader("1. Cargar Excel de Coordenadas:", type=["xlsx", "xls"], key="inegi_excel")
    zip_shp = st.file_uploader("2. Cargar Carpeta del Shapefile (.zip):", type=["zip"], key="inegi_zip")
    
    if excel_inegi and zip_shp:
        if st.button("🚀 Ejecutar Cruce Espacial"):
            with st.spinner("Procesando mapas..."):
                try:
                    import zipfile
                    import tempfile
                    
                    with tempfile.TemporaryDirectory() as tmpdir:
                        with zipfile.ZipFile(zip_shp, 'r') as zip_ref:
                            zip_ref.extractall(tmpdir)
                        
                        shp_file = None
                        for root, dirs, files in os.walk(tmpdir):
                            for file in files:
                                if file.endswith(".shp"):
                                    shp_file = os.path.join(root, file)
                                    break
                        
                        if not shp_file:
                            st.error("No se encontró ningún archivo .shp dentro del archivo .zip cargado.")
                        else:
                            df = pd.read_excel(excel_inegi)
                            gdf_mapa = gpd.read_file(shp_file)
                            
                            columnas_dict = {c.upper().strip(): c for c in df.columns}
                            lat_col = next((columnas_dict[c] for c in ["LAT", "LATITUD", "Y"] if c in columnas_dict), None)
                            lon_col = next((columnas_dict[c] for c in ["LON", "LONG", "LONGITUD", "X"] if c in columnas_dict), None)

                            if not lat_col or not lon_col:
                                st.error("No se encontraron columnas de coordenadas.")
                            else:
                                df[lat_col] = pd.to_numeric(df[lat_col], errors="coerce")
                                df[lon_col] = pd.to_numeric(df[lon_col], errors="coerce")
                                df = df.dropna(subset=[lat_col, lon_col]).copy()

                                for idx in df.index:
                                    if df.at[idx, lat_col] < 0 and df.at[idx, lon_col] > 0:
                                        df.at[idx, lat_col], df.at[idx, lon_col] = df.at[idx, lon_col], df.at[idx, lat_col]

                                geometria = [Point(xy) for xy in zip(df[lon_col], df[lat_col])]
                                gdf_puntos = gpd.GeoDataFrame(df, geometry=geometria, crs="EPSG:4326")
                                if gdf_mapa.crs != gdf_puntos.crs: 
                                    gdf_puntos = gdf_puntos.to_crs(gdf_mapa.crs)

                                resultado = gpd.sjoin(gdf_puntos, gdf_mapa, how="left", predicate="within")

                                def mapear(opc): return next((r for r in gdf_mapa.columns if r.upper() in opc), None)
                                c_col, c_alc, c_est, c_cp = mapear(["COLONIA", "NOM_COL", "ASENTAMIENTO"]), mapear(["ALCALDIA", "MUNICIPIO", "NOM_MUN"]), mapear(["ESTADO", "ENTIDAD", "NOM_ENT"]), mapear(["CP", "CODIGO_POSTAL", "CVEPOSTAL"])

                                resultado["COLONIA"] = resultado[c_col] if c_col else ""
                                resultado["ALCALDIA"] = resultado[c_alc] if c_alc else ""
                                resultado["ESTADO"] = resultado[c_est] if c_est else ""
                                resultado["CODIGO_POSTAL"] = resultado[c_cp] if c_cp else ""
                                resultado["GOOGLE_MAPS"] = resultado.apply(lambda r: f"https://www.google.com/maps?q={r[lat_col]},{r[lon_col]}", axis=1)

                                if "geometry" in resultado.columns: resultado.drop(columns="geometry", inplace=True)
                                if "index_right" in resultado.columns: resultado.drop(columns="index_right", inplace=True)

                                st.success("¡Cruce completado con éxito!")
                                buffer = io.BytesIO()
                                with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
                                    resultado.to_excel(writer, index=False)
                                st.download_button("⬇️ Descargar Reporte INEGI", data=buffer.getvalue(), file_name="REPORT_CRUCE_OFFLINE.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
                except Exception as e:
                    st.error(f"Error en cruce espacial: {e}")
