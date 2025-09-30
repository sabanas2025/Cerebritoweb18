import streamlit as st
import pandas as pd
import sqlite3
import hashlib
import smtplib
import random
import os
import io
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('Agg')
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, PageBreak, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
import folium
from streamlit_folium import folium_static
import requests
from PIL import Image as PILImage

# Configuración de la página
st.set_page_config(
    page_title="CerebritoWeb v18",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Base de datos
DB_NAME = "cerebritoweb.db"

def init_db():
    """Inicializa la base de datos"""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    
    # Tabla de usuarios
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        is_admin INTEGER DEFAULT 0,
        credits INTEGER DEFAULT 0,
        confirmed INTEGER DEFAULT 0,
        confirmation_code TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    
    # Tabla de búsquedas
    c.execute('''CREATE TABLE IF NOT EXISTS searches (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        phone_number TEXT,
        result TEXT,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id)
    )''')
    
    # Crear admin por defecto si no existe
    c.execute("SELECT * FROM users WHERE username='admin'")
    if not c.fetchone():
        admin_pass = hashlib.sha256("1234".encode()).hexdigest()
        c.execute("INSERT INTO users (username, password, email, is_admin, credits, confirmed) VALUES (?, ?, ?, 1, 999999, 1)",
                  ("admin", admin_pass, "admin@cerebritoweb.com"))
    
    conn.commit()
    conn.close()

def hash_password(password):
    """Hashea una contraseña"""
    return hashlib.sha256(password.encode()).hexdigest()

def send_confirmation_email(email, code):
    """Simula el envío de email de confirmación"""
    try:
        # Aquí iría tu configuración SMTP real
        # Por ahora solo mostramos el código
        return True
    except Exception as e:
        return False

def generate_confirmation_code():
    """Genera un código de confirmación de 6 dígitos"""
    return str(random.randint(100000, 999999))

def create_user(username, password, email, is_admin=False, credits=10):
    """Crea un nuevo usuario"""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    
    try:
        hashed_pass = hash_password(password)
        confirmation_code = generate_confirmation_code()
        
        c.execute("INSERT INTO users (username, password, email, is_admin, credits, confirmed, confirmation_code) VALUES (?, ?, ?, ?, ?, 0, ?)",
                  (username, hashed_pass, email, 1 if is_admin else 0, credits, confirmation_code))
        conn.commit()
        
        # Simular envío de email
        send_confirmation_email(email, confirmation_code)
        
        conn.close()
        return True, confirmation_code
    except sqlite3.IntegrityError:
        conn.close()
        return False, None

def verify_user(username, password):
    """Verifica las credenciales de un usuario"""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    
    hashed_pass = hash_password(password)
    c.execute("SELECT * FROM users WHERE username=? AND password=?", (username, hashed_pass))
    user = c.fetchone()
    
    conn.close()
    return user

def confirm_user(username, code):
    """Confirma un usuario con el código"""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    
    c.execute("SELECT * FROM users WHERE username=? AND confirmation_code=?", (username, code))
    user = c.fetchone()
    
    if user:
        c.execute("UPDATE users SET confirmed=1 WHERE username=?", (username,))
        conn.commit()
        conn.close()
        return True
    
    conn.close()
    return False

def get_user_credits(user_id):
    """Obtiene los créditos de un usuario"""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    
    c.execute("SELECT credits FROM users WHERE id=?", (user_id,))
    credits = c.fetchone()[0]
    
    conn.close()
    return credits

def update_credits(user_id, amount):
    """Actualiza los créditos de un usuario"""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    
    c.execute("UPDATE users SET credits = credits + ? WHERE id=?", (amount, user_id))
    conn.commit()
    conn.close()

def save_search(user_id, phone_number, result):
    """Guarda una búsqueda en la base de datos"""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    
    c.execute("INSERT INTO searches (user_id, phone_number, result) VALUES (?, ?, ?)",
              (user_id, phone_number, str(result)))
    conn.commit()
    conn.close()

def get_cached_search(user_id, phone_number):
    """Obtiene una búsqueda cacheada"""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    
    c.execute("SELECT result FROM searches WHERE user_id=? AND phone_number=? ORDER BY timestamp DESC LIMIT 1",
              (user_id, phone_number))
    result = c.fetchone()
    
    conn.close()
    return result[0] if result else None

def search_infonavit(phone_number):
    """Busca información en Infonavit (simulado)"""
    # Aquí iría tu lógica real de búsqueda en Infonavit
    # Por ahora retornamos datos simulados
    return {
        "nombre": f"Persona {phone_number[-4:]}",
        "direccion": f"Calle Ejemplo #{random.randint(1, 999)}",
        "colonia": "Colonia Ejemplo",
        "ciudad": "Ciudad de México",
        "cp": str(random.randint(10000, 99999)),
        "latitud": 19.4326 + random.uniform(-0.5, 0.5),
        "longitud": -99.1332 + random.uniform(-0.5, 0.5)
    }

def create_map(lat, lon, label="Ubicación"):
    """Crea un mapa interactivo con Folium"""
    m = folium.Map(location=[lat, lon], zoom_start=15)
    
    # Agregar marcador
    folium.Marker(
        [lat, lon],
        popup=label,
        tooltip=label,
        icon=folium.Icon(color='red', icon='info-sign')
    ).add_to(m)
    
    return m

def generate_pdf_report(data, charts, logo_path=None):
    """Genera un reporte PDF optimizado"""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, topMargin=0.5*inch, bottomMargin=0.5*inch)
    story = []
    styles = getSampleStyleSheet()
    
    # Título
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#2E4053'),
        spaceAfter=30,
        alignment=1
    )
    
    if logo_path and os.path.exists(logo_path):
        logo = Image(logo_path, width=2*inch, height=1*inch)
        story.append(logo)
        story.append(Spacer(1, 20))
    
    story.append(Paragraph("Reporte de Análisis de Llamadas", title_style))
    story.append(Paragraph(f"Fecha: {datetime.now().strftime('%d/%m/%Y %H:%M')}", styles['Normal']))
    story.append(Spacer(1, 30))
    
    # Resumen
    summary_data = [
        ['Total de números analizados:', str(len(data))],
        ['Fecha de análisis:', datetime.now().strftime('%d/%m/%Y')],
    ]
    
    summary_table = Table(summary_data, colWidths=[3*inch, 3*inch])
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.lightgrey),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    
    story.append(summary_table)
    story.append(Spacer(1, 20))
    
    # Agregar gráficas
    for chart_name, chart_buffer in charts.items():
        story.append(Paragraph(f"Gráfica: {chart_name}", styles['Heading2']))
        img = Image(chart_buffer, width=5*inch, height=3*inch)
        story.append(img)
        story.append(Spacer(1, 20))
    
    # Datos detallados (sin repeticiones)
    story.append(PageBreak())
    story.append(Paragraph("Detalles de Números Analizados", styles['Heading2']))
    story.append(Spacer(1, 10))
    
    # Eliminar duplicados
    unique_data = data.drop_duplicates(subset=['Número'])
    
    for idx, row in unique_data.iterrows():
        phone_info = f"<b>Número:</b> {row.get('Número', 'N/A')}<br/>"
        phone_info += f"<b>Nombre:</b> {row.get('Nombre', 'N/A')}<br/>"
        phone_info += f"<b>Dirección:</b> {row.get('Dirección', 'N/A')}<br/>"
        phone_info += f"<b>Coordenadas:</b> {row.get('Latitud', 'N/A')}, {row.get('Longitud', 'N/A')}"
        
        story.append(Paragraph(phone_info, styles['Normal']))
        story.append(Spacer(1, 10))
    
    doc.build(story)
    buffer.seek(0)
    return buffer

# Inicializar base de datos
init_db()

# Inicializar estado de sesión
if 'logged_in' not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.user = None
    st.session_state.user_id = None
    st.session_state.is_admin = False
    st.session_state.pending_confirmation = False
    st.session_state.pending_user = None
    st.session_state.analysis_results = None
    st.session_state.uploaded_data = None

# Leer parámetros de URL para mantener sesión
query_params = st.query_params
if 'session' in query_params and not st.session_state.logged_in:
    # Restaurar sesión desde parámetros
    pass

def login_page():
    """Página de login"""
    st.title("🧠 CerebritoWeb v18 - Sistema de Análisis de Llamadas")
    st.markdown("---")
    
    tab1, tab2 = st.tabs(["Iniciar Sesión", "Registrarse"])
    
    with tab1:
        st.subheader("Iniciar Sesión")
        username = st.text_input("Usuario", key="login_user")
        password = st.text_input("Contraseña", type="password", key="login_pass")
        
        col1, col2 = st.columns(2)
        
        with col1:
            if st.button("Ingresar", type="primary", use_container_width=True):
                if username and password:
                    user = verify_user(username, password)
                    if user:
                        if user[6] == 1:  # confirmed
                            st.session_state.logged_in = True
                            st.session_state.user = user[1]
                            st.session_state.user_id = user[0]
                            st.session_state.is_admin = user[4]
                            
                            # Actualizar parámetros de URL
                            st.query_params.update({"session": user[0]})
                            st.rerun()
                        else:
                            st.session_state.pending_confirmation = True
                            st.session_state.pending_user = username
                            st.warning("⚠️ Usuario no confirmado. Por favor, ingresa tu código de confirmación.")
                    else:
                        st.error("❌ Usuario o contraseña incorrectos")
                else:
                    st.warning("Por favor, completa todos los campos")
        
        with col2:
            if st.button("Limpiar", use_container_width=True):
                st.rerun()
        
        # Sección de confirmación
        if st.session_state.pending_confirmation:
            st.markdown("---")
            st.subheader("Confirmar Cuenta")
            conf_code = st.text_input("Código de confirmación (6 dígitos)", max_chars=6)
            
            if st.button("Confirmar", use_container_width=True):
                if confirm_user(st.session_state.pending_user, conf_code):
                    st.success("✅ Cuenta confirmada exitosamente. Ahora puedes iniciar sesión.")
                    st.session_state.pending_confirmation = False
                    st.session_state.pending_user = None
                    st.rerun()
                else:
                    st.error("❌ Código de confirmación incorrecto")
    
    with tab2:
        st.subheader("Registrarse")
        new_user = st.text_input("Nuevo Usuario", key="reg_user")
        new_email = st.text_input("Correo Electrónico", key="reg_email")
        new_pass = st.text_input("Nueva Contraseña", type="password", key="reg_pass")
        new_pass_confirm = st.text_input("Confirmar Contraseña", type="password", key="reg_pass_conf")
        
        if st.button("Crear Cuenta", type="primary", use_container_width=True):
            if new_user and new_email and new_pass and new_pass_confirm:
                if new_pass == new_pass_confirm:
                    success, code = create_user(new_user, new_pass, new_email)
                    if success:
                        st.success(f"✅ Usuario creado exitosamente!")
                        st.info(f"📧 Código de confirmación: **{code}**")
                        st.info("Copia este código y confírmalo en la sección de Iniciar Sesión")
                        st.session_state.pending_confirmation = True
                        st.session_state.pending_user = new_user
                    else:
                        st.error("❌ El usuario o email ya existe")
                else:
                    st.error("❌ Las contraseñas no coinciden")
            else:
                st.warning("⚠️ Por favor, completa todos los campos")

def admin_panel():
    """Panel de administración"""
    st.title("👤 Panel de Administración")
    st.markdown("---")
    
    # Obtener todos los usuarios
    conn = sqlite3.connect(DB_NAME)
    df_users = pd.read_sql_query("SELECT id, username, email, credits, confirmed, created_at FROM users WHERE is_admin=0", conn)
    conn.close()
    
    tab1, tab2, tab3 = st.tabs(["Gestión de Usuarios", "Crear Usuario", "Estadísticas"])
    
    with tab1:
        st.subheader("Lista de Usuarios")
        
        if not df_users.empty:
            for idx, user in df_users.iterrows():
                with st.expander(f"👤 {user['username']} - Créditos: {user['credits']}", expanded=False):
                    col1, col2, col3 = st.columns(3)
                    
                    with col1:
                        st.write(f"**Email:** {user['email']}")
                        st.write(f"**Confirmado:** {'✅' if user['confirmed'] else '❌'}")
                        st.write(f"**Creado:** {user['created_at']}")
                    
                    with col2:
                        credit_change = st.number_input(
                            "Modificar créditos",
                            min_value=-1000,
                            max_value=1000,
                            value=0,
                            step=1,
                            key=f"credits_{user['id']}"
                        )
                        
                        col_a, col_b = st.columns(2)
                        with col_a:
                            if st.button("➕ Agregar", key=f"add_{user['id']}", use_container_width=True):
                                update_credits(user['id'], abs(credit_change))
                                st.success(f"✅ {abs(credit_change)} créditos agregados")
                                st.rerun()
                        
                        with col_b:
                            if st.button("➖ Quitar", key=f"sub_{user['id']}", use_container_width=True):
                                update_credits(user['id'], -abs(credit_change))
                                st.success(f"✅ {abs(credit_change)} créditos quitados")
                                st.rerun()
                    
                    with col3:
                        if st.button("🗑️ Eliminar Usuario", key=f"del_{user['id']}", type="secondary", use_container_width=True):
                            conn = sqlite3.connect(DB_NAME)
                            c = conn.cursor()
                            c.execute("DELETE FROM users WHERE id=?", (user['id'],))
                            conn.commit()
                            conn.close()
                            st.success("✅ Usuario eliminado")
                            st.rerun()
        else:
            st.info("No hay usuarios registrados")
    
    with tab2:
        st.subheader("Crear Nuevo Usuario")
        
        col1, col2 = st.columns(2)
        
        with col1:
            admin_new_user = st.text_input("Usuario", key="admin_new_user")
            admin_new_email = st.text_input("Email", key="admin_new_email")
        
        with col2:
            admin_new_pass = st.text_input("Contraseña", type="password", key="admin_new_pass")
            admin_new_credits = st.number_input("Créditos iniciales", min_value=0, value=10, step=1)
        
        if st.button("Crear Usuario", type="primary"):
            if admin_new_user and admin_new_email and admin_new_pass:
                success, code = create_user(admin_new_user, admin_new_pass, admin_new_email, credits=admin_new_credits)
                if success:
                    st.success(f"✅ Usuario creado exitosamente!")
                    st.info(f"📧 Código de confirmación: **{code}**")
                    
                    # Sección inline de confirmación
                    st.markdown("---")
                    st.subheader("Confirmar Usuario Inmediatamente")
                    conf_code_inline = st.text_input("Ingresa el código de confirmación", max_chars=6, key="inline_conf")
                    
                    if st.button("Confirmar Ahora"):
                        if confirm_user(admin_new_user, conf_code_inline):
                            st.success("✅ Usuario confirmado exitosamente!")
                            st.rerun()
                        else:
                            st.error("❌ Código incorrecto")
                else:
                    st.error("❌ El usuario o email ya existe")
            else:
                st.warning("⚠️ Completa todos los campos")
    
    with tab3:
        st.subheader("Estadísticas del Sistema")
        
        conn = sqlite3.connect(DB_NAME)
        total_users = pd.read_sql_query("SELECT COUNT(*) as count FROM users WHERE is_admin=0", conn)['count'][0]
        total_searches = pd.read_sql_query("SELECT COUNT(*) as count FROM searches", conn)['count'][0]
        total_credits = pd.read_sql_query("SELECT SUM(credits) as total FROM users WHERE is_admin=0", conn)['total'][0]
        conn.close()
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric("Total Usuarios", total_users)
        with col2:
            st.metric("Total Búsquedas", total_searches)
        with col3:
            st.metric("Créditos Totales", total_credits or 0)

def user_panel():
    """Panel de usuario"""
    st.title("🧠 CerebritoWeb - Análisis de Llamadas")
    
    # Sidebar con info del usuario
    with st.sidebar:
        st.success(f"👤 Usuario: **{st.session_state.user}**")
        credits = get_user_credits(st.session_state.user_id)
        st.info(f"💳 Créditos disponibles: **{credits}**")
        
        st.markdown("---")
        
        if st.button("🚪 Cerrar Sesión", use_container_width=True):
            # Limpiar parámetros de URL
            st.query_params.clear()
            
            st.session_state.logged_in = False
            st.session_state.user = None
            st.session_state.user_id = None
            st.session_state.is_admin = False
            st.session_state.analysis_results = None
            st.session_state.uploaded_data = None
            st.rerun()
        
        st.markdown("---")
        st.subheader("Cambiar Contraseña")
        current_pass = st.text_input("Contraseña actual", type="password", key="current_pass")
        new_pass = st.text_input("Nueva contraseña", type="password", key="new_pass_change")
        new_pass_conf = st.text_input("Confirmar nueva", type="password", key="new_pass_conf")
        
        if st.button("Cambiar", use_container_width=True):
            if current_pass and new_pass and new_pass_conf:
                user = verify_user(st.session_state.user, current_pass)
                if user:
                    if new_pass == new_pass_conf:
                        conn = sqlite3.connect(DB_NAME)
                        c = conn.cursor()
                        c.execute("UPDATE users SET password=? WHERE id=?", 
                                (hash_password(new_pass), st.session_state.user_id))
                        conn.commit()
                        conn.close()
                        st.success("✅ Contraseña actualizada")
                    else:
                        st.error("❌ Las contraseñas no coinciden")
                else:
                    st.error("❌ Contraseña actual incorrecta")
    
    # Contenido principal
    st.markdown("---")
    
    # Upload de logo
    logo_file = st.file_uploader("📷 Subir logo para el reporte (opcional)", type=['png', 'jpg', 'jpeg'])
    logo_path = None
    
    if logo_file:
        # Guardar logo temporalmente
        logo_path = f"temp_logo_{st.session_state.user_id}.png"
        with open(logo_path, "wb") as f:
            f.write(logo_file.getbuffer())
        st.success("✅ Logo cargado exitosamente")
    
    st.markdown("---")
    
    # Upload de archivo Excel
    st.subheader("📊 Cargar Archivo de Números")
    uploaded_file = st.file_uploader("Selecciona un archivo Excel (.xlsx, .xls)", type=['xlsx', 'xls'])
    
    if uploaded_file:
        try:
            df = pd.read_excel(uploaded_file)
            
            st.success(f"✅ Archivo cargado: {len(df)} filas")
            
            # Seleccionar fila de encabezados
            header_row = st.number_input(
                "Selecciona la fila de encabezados (0 = primera fila)",
                min_value=0,
                max_value=len(df)-1,
                value=0,
                step=1
            )
            
            # Recargar con la fila correcta
            df = pd.read_excel(uploaded_file, header=header_row)
            
            st.write("Vista previa de los datos:")
            st.dataframe(df.head(10))
            
            # Seleccionar columnas
            st.subheader("🔧 Configuración de Columnas")
            
            col1, col2 = st.columns(2)
            
            with col1:
                phone_col = st.selectbox("Columna de números telefónicos", df.columns)
            
            with col2:
                date_col = st.selectbox("Columna de fecha (opcional)", ['Ninguna'] + list(df.columns))
            
            st.session_state.uploaded_data = {
                'df': df,
                'phone_col': phone_col,
                'date_col': date_col if date_col != 'Ninguna' else None
            }
            
            st.markdown("---")
            
            if st.button("🔍 Iniciar Análisis", type="primary", use_container_width=True):
                if credits > 0:
                    with st.spinner("Analizando números... Esto puede tomar unos momentos."):
                        results = []
                        progress_bar = st.progress(0)
                        
                        unique_phones = df[phone_col].dropna().unique()
                        
                        for idx, phone in enumerate(unique_phones):
                            # Verificar cache
                            cached = get_cached_search(st.session_state.user_id, str(phone))
                            
                            if cached:
                                result = eval(cached)  # Convertir string a dict
                            else:
                                # Buscar en Infonavit
                                result = search_infonavit(str(phone))
                                result['numero'] = phone
                                
                                # Guardar en cache
                                save_search(st.session_state.user_id, str(phone), result)
                            
                            results.append(result)
                            progress_bar.progress((idx + 1) / len(unique_phones))
                        
                        progress_bar.empty()
                        
                        # Crear DataFrame de resultados
                        results_df = pd.DataFrame(results)
                        results_df.columns = ['Número', 'Nombre', 'Dirección', 'Colonia', 'Ciudad', 'CP', 'Latitud', 'Longitud']
                        
                        st.session_state.analysis_results = results_df
                        
                        st.success(f"✅ Análisis completado: {len(results_df)} números únicos procesados")
                else:
                    st.error("❌ No tienes créditos suficientes")
        
        except Exception as e:
            st.error(f"❌ Error al procesar el archivo: {str(e)}")
    
    # Mostrar resultados si existen
    if st.session_state.analysis_results is not None:
        st.markdown("---")
        st.subheader("📈 Resultados del Análisis")
        
        results_df = st.session_state.analysis_results
        
        # Mostrar tabla de resultados
        st.dataframe(results_df, use_container_width=True)
        
        # Estadísticas
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric("Total Números", len(results_df))
        with col2:
            st.metric("Ciudades Únicas", results_df['Ciudad'].nunique())
        with col3:
            st.metric("Colonias Únicas", results_df['Colonia'].nunique())
        
        st.markdown("---")
        
        # Gráficas
        st.subheader("📊 Gráficas de Análisis")
        
        tab1, tab2, tab3 = st.tabs(["Por Ciudad", "Por Colonia", "Distribución CP"])
        
        charts = {}
        
        with tab1:
            fig, ax = plt.subplots(figsize=(10, 6))
            city_counts = results_df['Ciudad'].value_counts().head(10)
            city_counts.plot(kind='bar', ax=ax, color='steelblue')
            ax.set_title('Top 10 Ciudades', fontsize=16, fontweight='bold')
            ax.set_xlabel('Ciudad', fontsize=12)
            ax.set_ylabel('Cantidad', fontsize=12)
            plt.xticks(rotation=45, ha='right')
            plt.tight_layout()
            
            buf = io.BytesIO()
            plt.savefig(buf, format='png', dpi=150)
            buf.seek(0)
            charts['Por Ciudad'] = buf
            
            st.pyplot(fig)
            plt.close()
        
        with tab2:
            fig, ax = plt.subplots(figsize=(10, 6))
            colonia_counts = results_df['Colonia'].value_counts().head(10)
            colonia_counts.plot(kind='barh', ax=ax, color='coral')
            ax.set_title('Top 10 Colonias', fontsize=16, fontweight='bold')
            ax.set_xlabel('Cantidad', fontsize=12)
            ax.set_ylabel('Colonia', fontsize=12)
            plt.tight_layout()
            
            buf = io.BytesIO()
            plt.savefig(buf, format='png', dpi=150)
            buf.seek(0)
            charts['Por Colonia'] = buf
            
            st.pyplot(fig)
            plt.close()
        
        with tab3:
            fig, ax = plt.subplots(figsize=(10, 6))
            cp_counts = results_df['CP'].value_counts().head(15)
            ax.pie(cp_counts, labels=cp_counts.index, autopct='%1.1f%%', startangle=90)
            ax.set_title('Distribución por Código Postal', fontsize=16, fontweight='bold')
            plt.tight_layout()
            
            buf = io.BytesIO()
            plt.savefig(buf, format='png', dpi=150)
            buf.seek(0)
            charts['Distribución CP'] = buf
            
            st.pyplot(fig)
            plt.close()
        
        st.markdown("---")
        
        # Mapas interactivos
        st.subheader("🗺️ Mapas Interactivos")
        
        # Seleccionar número para ver en mapa
        selected_number = st.selectbox(
            "Selecciona un número para ver su ubicación:",
            results_df['Número'].tolist()
        )
        
        if selected_number:
            row = results_df[results_df['Número'] == selected_number].iloc[0]
            lat = row['Latitud']
            lon = row['Longitud']
            
            col1, col2 = st.columns(2)
            
            with col1:
                st.write("**Google Maps (Mapa)**")
                maps_url = f"https://www.google.com/maps?q={lat},{lon}"
                st.markdown(f"[🗺️ Abrir en Google Maps]({maps_url})")
                
                # Mapa con Folium
                m = create_map(lat, lon, f"{row['Nombre']} - {row['Dirección']}")
                folium_static(m, width=400, height=300)
            
            with col2:
                st.write("**Google Street View**")
                street_url = f"https://www.google.com/maps/@?api=1&map_action=pano&viewpoint={lat},{lon}"
                st.markdown(f"[👁️ Ver en Street View]({street_url})")
                
                # Thumbnail de street view (sin API)
                st.info("Haz clic en el enlace para ver Street View en una nueva pestaña")
        
        st.markdown("---")
        
        # Exportar PDF
        st.subheader("📄 Exportar Reporte")
        
        col1, col2 = st.columns([3, 1])
        
        with col1:
            st.info("⚠️ Al descargar el PDF se descontará 1 crédito de tu cuenta")
        
        with col2:
            if st.button("📥 Generar PDF", type="primary", use_container_width=True):
                try:
                    with st.spinner("Generando PDF..."):
                        pdf_buffer = generate_pdf_report(results_df, charts, logo_path)
                        
                        # Descontar crédito
                        update_credits(st.session_state.user_id, -1)
                        
                        st.download_button(
                            label="⬇️ Descargar Reporte PDF",
                            data=pdf_buffer,
                            file_name=f"reporte_analisis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
                            mime="application/pdf",
                            use_container_width=True
                        )
                        
                        st.success("✅ PDF generado exitosamente. Crédito descontado.")
                        
                        # No borrar resultados hasta que el usuario refresque o cierre sesión
                        
                except Exception as e:
                    st.error(f"❌ Error al generar PDF: {str(e)}")
        
        # Botón para nueva búsqueda
        if st.button("🔄 Nueva Búsqueda", use_container_width=True):
            st.session_state.analysis_results = None
            st.session_state.uploaded_data = None
            st.rerun()

# Aplicación principal
def main():
    """Función principal de la aplicación"""
    
    if not st.session_state.logged_in:
        login_page()
    else:
        if st.session_state.is_admin:
            # Panel de administración
            tabs = st.tabs(["👤 Administración", "🧠 Análisis"])
            
            with tabs[0]:
                admin_panel()
            
            with tabs[1]:
                user_panel()
        else:
            # Panel de usuario normal
            user_panel()

if __name__ == "__main__":
    main()