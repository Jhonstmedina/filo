"""
===============================================================================
FILO - The Cut of Kings
Aplicación Principal (Flask)
===============================================================================

Rutas:
    PÚBLICAS:
        /                                          → Landing page
        /calendario/<barbero_id>                   → Agendamiento
        /api/servicios/<barbero_id>                → JSON servicios
        /api/horarios/<barbero_id>/<fecha>/<sid>   → JSON slots
        /api/agendar                               → POST crear cita
        /registro-barbero                          → Registro público de barberos

    AUTH:
        /login                                     → Login admin/barbero
        /logout                                    → Cerrar sesión

    ADMIN (/admin/...):
        /admin                                     → Dashboard
        /admin/barberos                            → Gestionar barberos
        /admin/barberos/<id>/aprobar               → Aprobar barbero
        /admin/barberos/<id>/deshabilitar          → Deshabilitar barbero
        /admin/barberos/<id>/activar               → Reactivar barbero
        /admin/barberos/<id>/eliminar              → Eliminar barbero
        /admin/citas                               → Ver todas las citas
        /admin/citas/<id>/cancelar                 → Cancelar cita

    BARBERO (/barbero/...):
        /barbero                                   → Mi agenda
        /barbero/servicios                         → Mis servicios
        /barbero/servicios/crear                   → Crear servicio
        /barbero/servicios/<id>/editar             → Editar servicio
        /barbero/servicios/<id>/toggle             → Activar/desactivar
        /barbero/horarios                          → Mis horarios
        /barbero/horarios/guardar                  → Guardar horarios
        /barbero/bloqueos                          → Mis bloqueos
        /barbero/bloqueos/crear                    → Crear bloqueo
        /barbero/bloqueos/<id>/eliminar            → Eliminar bloqueo
===============================================================================
"""

import os
import uuid
from functools import wraps
from datetime import datetime, timedelta
from flask import (
    Flask, render_template, request, jsonify,
    redirect, url_for, session, flash
)
from werkzeug.utils import secure_filename
from config import Config
from database import (
    inicializar_db, get_connection,
    # Auth
    autenticar_usuario, obtener_usuario, crear_usuario_barbero, username_existe,
    # Barberos
    obtener_barberos, obtener_todos_barberos, obtener_barbero,
    obtener_barbero_cualquier_estado, crear_barbero, actualizar_barbero,
    cambiar_estado_barbero, eliminar_barbero, asignar_calendar_id,
    
    # Servicios
    obtener_servicios_barbero, obtener_todos_servicios_barbero, obtener_servicio,
    obtener_servicio_cualquier_estado, obtener_servicios_globales,
    obtener_servicios_unicos_barbero, obtener_ids_servicios_asignados,
    crear_servicio, crear_servicio_global, actualizar_servicio,
    actualizar_servicio_global, eliminar_servicio_global,
    cambiar_estado_servicio, sincronizar_servicios_barbero,
    # Horarios
    obtener_todos_horarios_barbero, guardar_horarios_barbero,
    # Bloqueos
    obtener_bloqueos_barbero, crear_bloqueo, eliminar_bloqueo,
    # Citas
    obtener_horarios_disponibles, guardar_cita, cancelar_cita, completar_cita,
    obtener_cita, obtener_citas_detalladas, obtener_todas_citas_fecha,
    obtener_citas_recientes,
    # Stats
    obtener_estadisticas,
)
from google_calendar import (
    calendar_disponible, crear_calendario_barbero,
    crear_evento_cita, eliminar_evento_cita,
)


# =============================================================================
# INICIALIZACIÓN
# =============================================================================

app = Flask(__name__)
app.secret_key = Config.SECRET_KEY
app.config["MAX_CONTENT_LENGTH"] = Config.MAX_CONTENT_LENGTH

inicializar_db()

# Asegurar que el directorio de uploads exista
os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)


def guardar_imagen(archivo):
    """
    Guarda un archivo de imagen subido. Retorna la ruta relativa para la BD,
    o None si el archivo no es válido.
    """
    if not archivo or archivo.filename == "":
        return None

    filename = secure_filename(archivo.filename)
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    if ext not in Config.ALLOWED_EXTENSIONS:
        return None

    # Nombre único para evitar colisiones
    nuevo_nombre = f"{uuid.uuid4().hex[:12]}.{ext}"
    ruta_completa = os.path.join(Config.UPLOAD_FOLDER, nuevo_nombre)
    archivo.save(ruta_completa)

    # Retorna ruta relativa desde /static/
    return f"/static/img/barberos/{nuevo_nombre}"


# =============================================================================
# DECORADORES DE PROTECCIÓN
# =============================================================================

def login_required(f):
    """Requiere sesión activa. Redirige a /login si no hay."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("Inicia sesión para continuar", "error")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    """Requiere rol admin."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("Inicia sesión para continuar", "error")
            return redirect(url_for("login"))
        if session.get("rol") != "admin":
            flash("No tienes permisos para acceder", "error")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


def barbero_required(f):
    """Requiere rol barbero."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("Inicia sesión para continuar", "error")
            return redirect(url_for("login"))
        if session.get("rol") != "barbero":
            flash("No tienes permisos para acceder", "error")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


# =============================================================================
# RUTAS PÚBLICAS — Páginas
# =============================================================================

@app.route("/")
def index():
    """Landing page con barberos activos."""
    barberos = obtener_barberos()
    return render_template("index.html", barberos=barberos)


@app.route("/calendario/<int:barbero_id>")
def calendario(barbero_id):
    """Página de agendamiento: Servicio → Fecha → Hora → Confirmar."""
    barbero = obtener_barbero(barbero_id)
    if not barbero:
        return "Barbero no encontrado", 404
    servicios = obtener_servicios_barbero(barbero_id)
    return render_template("calendario.html", barbero=barbero, servicios=servicios)


# =============================================================================
# RUTAS PÚBLICAS — API
# =============================================================================

@app.route("/api/servicios/<int:barbero_id>")
def api_servicios(barbero_id):
    """JSON: servicios activos de un barbero."""
    barbero = obtener_barbero(barbero_id)
    if not barbero:
        return jsonify({"error": "Barbero no encontrado"}), 404
    return jsonify(obtener_servicios_barbero(barbero_id))


@app.route("/api/horarios/<int:barbero_id>/<fecha>/<int:servicio_id>")
def api_horarios(barbero_id, fecha, servicio_id):
    """JSON: slots disponibles considerando duración del servicio."""
    barbero = obtener_barbero(barbero_id)
    if not barbero:
        return jsonify({"error": "Barbero no encontrado"}), 404

    servicio = obtener_servicio(servicio_id)
    if not servicio:
        return jsonify({"error": "Servicio no encontrado"}), 404
    if servicio["barbero_id"] != barbero_id:
        return jsonify({"error": "El servicio no pertenece a este barbero"}), 400

    horarios = obtener_horarios_disponibles(barbero_id, fecha, servicio["duracion_min"])
    return jsonify(horarios)


@app.route("/api/agendar", methods=["POST"])
def api_agendar():
    """Crea una nueva cita con validaciones completas."""
    data = request.json

    campos = ["barbero_id", "servicio_id", "fecha", "hora", "cliente", "telefono"]
    for campo in campos:
        if not data.get(campo):
            return jsonify({"success": False, "error": f"Campo '{campo}' obligatorio"}), 400

    barbero = obtener_barbero(data["barbero_id"])
    if not barbero:
        return jsonify({"success": False, "error": "Barbero no encontrado"}), 404

    servicio = obtener_servicio(data["servicio_id"])
    if not servicio:
        return jsonify({"success": False, "error": "Servicio no encontrado"}), 404
    if servicio["barbero_id"] != data["barbero_id"]:
        return jsonify({"success": False, "error": "Servicio no pertenece al barbero"}), 400

    horarios = obtener_horarios_disponibles(data["barbero_id"], data["fecha"], servicio["duracion_min"])
    slot = next((h for h in horarios if h["hora"] == data["hora"]), None)
    if not slot or not slot["disponible"]:
        return jsonify({"success": False, "error": "Horario no disponible"}), 409

    cita_id = guardar_cita(
        barbero_id=data["barbero_id"],
        servicio_id=data["servicio_id"],
        fecha=data["fecha"],
        hora=data["hora"],
        duracion_min=servicio["duracion_min"],
        cliente=data["cliente"].strip(),
        telefono=data["telefono"].strip(),
        notas_cliente=data.get("notas_cliente", "").strip(),
    )

    # Crear evento en Google Calendar
    if barbero.get("calendar_id") and calendar_disponible():
        evento_id = crear_evento_cita(
            calendar_id=barbero["calendar_id"],
            fecha=data["fecha"],
            hora=data["hora"],
            duracion_min=servicio["duracion_min"],
            cliente=data["cliente"].strip(),
            telefono=data["telefono"].strip(),
            servicio_nombre=servicio["nombre"],
            barbero_nombre=barbero["nombre"],
        )
        if evento_id:
            conn = get_connection()
            conn.execute(
                "UPDATE citas SET evento_calendar_id = ? WHERE id = ?",
                (evento_id, cita_id)
            )
            conn.commit()
            conn.close()

    return jsonify({"success": True, "cita_id": cita_id, "mensaje": "Cita agendada exitosamente"})


# =============================================================================
# REGISTRO PÚBLICO DE BARBEROS
# =============================================================================

@app.route("/registro-barbero", methods=["GET", "POST"])
def registro_barbero():
    """Formulario público para que un barbero se registre. Admin aprueba después."""
    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()
        especialidad = request.form.get("especialidad", "").strip()
        experiencia = request.form.get("experiencia", "").strip()
        email = request.form.get("email", "").strip().lower()
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "").strip()

        # Validaciones
        if not all([nombre, especialidad, experiencia, email, username, password]):
            flash("Todos los campos son obligatorios", "error")
            return redirect(url_for("registro_barbero"))
        
        if "@" not in email or "." not in email:
            flash("Ingresa un email válido de Gmail", "error")
            return redirect(url_for("registro_barbero"))

        if len(password) < 6:
            flash("La contraseña debe tener al menos 6 caracteres", "error")
            return redirect(url_for("registro_barbero"))

        if username_existe(username):
            flash("Ese nombre de usuario ya está en uso", "error")
            return redirect(url_for("registro_barbero"))

        # Crear barbero (pendiente de aprobación)
        barbero_id = crear_barbero(nombre, especialidad, experiencia, email=email, activo=0)

        # Crear usuario vinculado
        crear_usuario_barbero(username, password, nombre, barbero_id)

        flash("¡Registro exitoso! El administrador revisará tu solicitud.", "exito")
        return redirect(url_for("login"))

    return render_template("registro_barbero.html")


# =============================================================================
# AUTH — Login / Logout
# =============================================================================

@app.route("/login", methods=["GET", "POST"])
def login():
    """Login para admin y barberos."""
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "").strip()

        user = autenticar_usuario(username, password)
        if not user:
            flash("Credenciales inválidas", "error")
            return redirect(url_for("login"))

        # Si es barbero, verificar que el barbero esté activo
        if user["rol"] == "barbero" and user["barbero_id"]:
            barbero = obtener_barbero_cualquier_estado(user["barbero_id"])
            if not barbero or barbero["activo"] != 1:
                flash("Tu cuenta aún no ha sido aprobada por el administrador", "error")
                return redirect(url_for("login"))

        # Crear sesión
        session["user_id"] = user["id"]
        session["username"] = user["username"]
        session["nombre"] = user["nombre"]
        session["rol"] = user["rol"]
        session["barbero_id"] = user.get("barbero_id")

        # Redirigir según rol
        if user["rol"] == "admin":
            return redirect(url_for("admin_dashboard"))
        else:
            return redirect(url_for("barbero_dashboard"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    """Cierra sesión."""
    session.clear()
    flash("Sesión cerrada", "exito")
    return redirect(url_for("login"))


# =============================================================================
# ADMIN — Dashboard
# =============================================================================

@app.route("/admin")
@admin_required
def admin_dashboard():
    """Dashboard principal del admin con estadísticas y citas recientes."""
    stats = obtener_estadisticas()
    citas_recientes = obtener_citas_recientes(10)
    return render_template("admin/dashboard.html", stats=stats, citas=citas_recientes)


# =============================================================================
# ADMIN — Barberos
# =============================================================================

@app.route("/admin/barberos")
@admin_required
def admin_barberos():
    """Lista todos los barberos (activos, pendientes, deshabilitados)."""
    barberos = obtener_todos_barberos()
    return render_template("admin/barberos.html", barberos=barberos)


@app.route("/admin/barberos/<int:barbero_id>/aprobar", methods=["POST"])
@admin_required
def admin_aprobar_barbero(barbero_id):
    """Aprueba un barbero pendiente. Crea su Google Calendar si está disponible."""
    barbero = obtener_barbero_cualquier_estado(barbero_id)
    if not barbero:
        flash("Barbero no encontrado", "error")
        return redirect(url_for("admin_barberos"))

    cambiar_estado_barbero(barbero_id, 1)

    if not barbero.get("calendar_id") and calendar_disponible():
        cal_id = crear_calendario_barbero(
            barbero["nombre"],
            email_barbero=barbero.get("email", ""),
            email_admin=Config.ADMIN_EMAIL,
        )
        if cal_id:
            asignar_calendar_id(barbero_id, cal_id)
            flash("Barbero aprobado y Google Calendar creado", "exito")
        else:
            flash("Barbero aprobado (Calendar no se pudo crear)", "exito")
    else:
        flash("Barbero aprobado exitosamente", "exito")

    return redirect(url_for("admin_barberos"))


@app.route("/admin/barberos/<int:barbero_id>/deshabilitar", methods=["POST"])
@admin_required
def admin_deshabilitar_barbero(barbero_id):
    """Deshabilita un barbero."""
    cambiar_estado_barbero(barbero_id, 2)
    flash("Barbero deshabilitado", "exito")
    return redirect(url_for("admin_barberos"))


@app.route("/admin/barberos/<int:barbero_id>/activar", methods=["POST"])
@admin_required
def admin_activar_barbero(barbero_id):
    """Reactiva un barbero deshabilitado."""
    cambiar_estado_barbero(barbero_id, 1)
    flash("Barbero activado", "exito")
    return redirect(url_for("admin_barberos"))


@app.route("/admin/barberos/<int:barbero_id>/eliminar", methods=["POST"])
@admin_required
def admin_eliminar_barbero(barbero_id):
    """Elimina un barbero y todos sus datos."""
    eliminar_barbero(barbero_id)
    flash("Barbero eliminado", "exito")
    return redirect(url_for("admin_barberos"))


@app.route("/admin/barberos/<int:barbero_id>/editar", methods=["GET", "POST"])
@admin_required
def admin_editar_barbero(barbero_id):
    """Admin edita datos de un barbero (incluye foto y precios de servicios)."""
    barbero = obtener_barbero_cualquier_estado(barbero_id)
    if not barbero:
        flash("Barbero no encontrado", "error")
        return redirect(url_for("admin_barberos"))

    servicios = obtener_todos_servicios_barbero(barbero_id)

    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()
        especialidad = request.form.get("especialidad", "").strip()
        experiencia = request.form.get("experiencia", "").strip()

        # Imagen: si sube nueva, reemplaza; si no, mantiene la actual
        imagen = barbero["imagen"]
        if "imagen" in request.files:
            nueva_imagen = guardar_imagen(request.files["imagen"])
            if nueva_imagen:
                imagen = nueva_imagen

        actualizar_barbero(barbero_id, nombre, especialidad, experiencia, imagen)

        # Actualizar precios de servicios (solo admin puede cambiar precios)
        for servicio in servicios:
            precio_key = f"precio_{servicio['id']}"
            if precio_key in request.form:
                nuevo_precio = float(request.form.get(precio_key, 0))
                actualizar_servicio(
                    servicio["id"], servicio["nombre"], servicio["descripcion"],
                    servicio["duracion_min"], nuevo_precio
                )

        # Crear servicio único nuevo (si se llenó el formulario)
        nuevo_nombre = request.form.get("nuevo_nombre", "").strip()
        if nuevo_nombre:
            nuevo_desc = request.form.get("nuevo_descripcion", "").strip()
            nuevo_dur = int(request.form.get("nuevo_duracion", 30))
            nuevo_precio = float(request.form.get("nuevo_precio", 0))
            crear_servicio(barbero_id, nuevo_nombre, nuevo_desc, nuevo_dur, nuevo_precio)
            
        flash("Barbero actualizado", "exito")
        return redirect(url_for("admin_barberos"))

    servicios_globales = obtener_servicios_globales()
    ids_asignados = obtener_ids_servicios_asignados(barbero_id)
    servicios_unicos = obtener_servicios_unicos_barbero(barbero_id)
    horarios = obtener_todos_horarios_barbero(barbero_id)

    return render_template("admin/editar_barbero.html",
                           barbero=barbero,
                           servicios_globales=servicios_globales,
                           ids_asignados=ids_asignados,
                           servicios_unicos=servicios_unicos,
                           horarios=horarios)

@app.route("/admin/barberos/<int:barbero_id>/horarios", methods=["POST"])
@admin_required
def admin_horarios_barbero(barbero_id):
    """Admin guarda horarios de un barbero."""
    data = request.json
    if not data or "horarios" not in data:
        return jsonify({"success": False, "error": "Datos inválidos"}), 400
    guardar_horarios_barbero(barbero_id, data["horarios"])
    return jsonify({"success": True, "mensaje": "Horarios guardados"})

# =============================================================================
# ADMIN — Servicios Globales
# =============================================================================

@app.route("/admin/servicios")
@admin_required
def admin_servicios():
    servicios = obtener_servicios_globales()
    return render_template("admin/servicios.html", servicios=servicios)


@app.route("/admin/servicios/crear", methods=["GET", "POST"])
@admin_required
def admin_crear_servicio():
    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()
        descripcion = request.form.get("descripcion", "").strip()
        duracion_min = int(request.form.get("duracion_min", 30))
        precio = float(request.form.get("precio", 0))
        es_estilo_libre = 1 if request.form.get("es_estilo_libre") else 0

        if not nombre:
            flash("El nombre es obligatorio", "error")
            return redirect(url_for("admin_crear_servicio"))

        crear_servicio_global(nombre, descripcion, duracion_min, precio, es_estilo_libre)
        flash("Servicio global creado", "exito")
        return redirect(url_for("admin_servicios"))

    return render_template("admin/servicio_form.html", servicio=None)


@app.route("/admin/servicios/<int:servicio_id>/editar", methods=["GET", "POST"])
@admin_required
def admin_editar_servicio(servicio_id):
    servicio = obtener_servicio_cualquier_estado(servicio_id)
    if not servicio or not servicio.get("es_global"):
        flash("Servicio no encontrado", "error")
        return redirect(url_for("admin_servicios"))

    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()
        descripcion = request.form.get("descripcion", "").strip()
        duracion_min = int(request.form.get("duracion_min", 30))
        precio = float(request.form.get("precio", 0))

        actualizar_servicio_global(servicio_id, nombre, descripcion, duracion_min, precio)
        flash("Servicio actualizado", "exito")
        return redirect(url_for("admin_servicios"))

    return render_template("admin/servicio_form.html", servicio=servicio)


@app.route("/admin/servicios/<int:servicio_id>/eliminar", methods=["POST"])
@admin_required
def admin_eliminar_servicio(servicio_id):
    eliminar_servicio_global(servicio_id)
    flash("Servicio eliminado", "exito")
    return redirect(url_for("admin_servicios"))


@app.route("/admin/servicios/<int:servicio_id>/toggle", methods=["POST"])
@admin_required
def admin_toggle_servicio(servicio_id):
    servicio = obtener_servicio_cualquier_estado(servicio_id)
    if servicio:
        cambiar_estado_servicio(servicio_id, 0 if servicio["activo"] else 1)
        flash("Estado del servicio actualizado", "exito")
    return redirect(url_for("admin_servicios"))

# =============================================================================
# ADMIN — Citas
# =============================================================================

@app.route("/admin/citas")
@admin_required
def admin_citas():
    """Ver citas por fecha. Por defecto muestra hoy."""
    fecha = request.args.get("fecha", datetime.now().strftime("%Y-%m-%d"))
    citas = obtener_todas_citas_fecha(fecha)

    # Navegación de fechas
    from datetime import timedelta
    fecha_obj = datetime.strptime(fecha, "%Y-%m-%d")
    fecha_anterior = (fecha_obj - timedelta(days=1)).strftime("%Y-%m-%d")
    fecha_siguiente = (fecha_obj + timedelta(days=1)).strftime("%Y-%m-%d")

    return render_template("admin/citas.html", citas=citas, fecha=fecha,
                           fecha_anterior=fecha_anterior, fecha_siguiente=fecha_siguiente)


@app.route("/admin/citas/<int:cita_id>/cancelar", methods=["POST"])
@admin_required
def admin_cancelar_cita(cita_id):
    """Admin cancela una cita. Elimina evento de Calendar si existe."""
    cita = obtener_cita(cita_id)
    if cita and cita.get("evento_calendar_id") and cita.get("barbero_calendar_id"):
        eliminar_evento_cita(cita["barbero_calendar_id"], cita["evento_calendar_id"])

    cancelar_cita(cita_id)
    flash("Cita cancelada", "exito")
    return redirect(request.referrer or url_for("admin_citas"))


# =============================================================================
# BARBERO — Dashboard (Mi Agenda)
# =============================================================================

@app.route("/barbero")
@barbero_required
def barbero_dashboard():
    """Agenda del barbero: citas del día seleccionado."""
    barbero_id = session["barbero_id"]
    fecha = request.args.get("fecha", datetime.now().strftime("%Y-%m-%d"))
    citas = obtener_citas_detalladas(barbero_id, fecha)
    return render_template("barbero/dashboard.html", citas=citas, fecha=fecha)


# =============================================================================
# BARBERO — Servicios
# =============================================================================

@app.route("/barbero/servicios")
@barbero_required
def barbero_servicios():
    """Lista de servicios del barbero."""
    barbero_id = session["barbero_id"]
    servicios = obtener_todos_servicios_barbero(barbero_id)
    return render_template("barbero/servicios.html", servicios=servicios)


@app.route("/barbero/servicios/crear", methods=["GET", "POST"])
@barbero_required
def barbero_crear_servicio():
    """Crear un nuevo servicio."""
    if request.method == "POST":
        barbero_id = session["barbero_id"]
        nombre = request.form.get("nombre", "").strip()
        descripcion = request.form.get("descripcion", "").strip()
        duracion_min = int(request.form.get("duracion_min", 30))

        if not nombre:
            flash("El nombre es obligatorio", "error")
            return redirect(url_for("barbero_crear_servicio"))

        crear_servicio(barbero_id, nombre, descripcion, duracion_min)
        flash("Servicio creado. El admin asignará el precio.", "exito")
        return redirect(url_for("barbero_servicios"))

    return render_template("barbero/servicio_form.html", servicio=None)


@app.route("/barbero/servicios/<int:servicio_id>/editar", methods=["GET", "POST"])
@barbero_required
def barbero_editar_servicio(servicio_id):
    """Editar un servicio existente (barbero cambia nombre, descripción, duración)."""
    servicio = obtener_servicio(servicio_id)
    if not servicio or servicio["barbero_id"] != session["barbero_id"]:
        flash("Servicio no encontrado", "error")
        return redirect(url_for("barbero_servicios"))

    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()
        descripcion = request.form.get("descripcion", "").strip()
        duracion_min = int(request.form.get("duracion_min", 30))

        actualizar_servicio(servicio_id, nombre, descripcion, duracion_min, servicio["precio"])
        flash("Servicio actualizado", "exito")
        return redirect(url_for("barbero_servicios"))

    return render_template("barbero/servicio_form.html", servicio=servicio)


@app.route("/barbero/servicios/<int:servicio_id>/toggle", methods=["POST"])
@barbero_required
def barbero_toggle_servicio(servicio_id):
    """Activa/desactiva un servicio."""
    servicio = obtener_servicio(servicio_id)
    if servicio and servicio["barbero_id"] == session["barbero_id"]:
        cambiar_estado_servicio(servicio_id, 0 if servicio["activo"] else 1)
        flash("Estado del servicio actualizado", "exito")
    return redirect(url_for("barbero_servicios"))


# =============================================================================
# BARBERO — Horarios
# =============================================================================

@app.route("/barbero/horarios", methods=["GET"])
@barbero_required
def barbero_horarios():
    """Ver y gestionar horarios semanales."""
    barbero_id = session["barbero_id"]
    horarios = obtener_todos_horarios_barbero(barbero_id)
    return render_template("barbero/horarios.html", horarios=horarios)


@app.route("/barbero/horarios/guardar", methods=["POST"])
@barbero_required
def barbero_guardar_horarios():
    """Guarda los horarios semanales (reemplaza todos)."""
    barbero_id = session["barbero_id"]
    data = request.json

    if not data or "horarios" not in data:
        return jsonify({"success": False, "error": "Datos inválidos"}), 400

    guardar_horarios_barbero(barbero_id, data["horarios"])
    return jsonify({"success": True, "mensaje": "Horarios guardados"})


# =============================================================================
# BARBERO — Bloqueos
# =============================================================================

@app.route("/barbero/bloqueos")
@barbero_required
def barbero_bloqueos():
    """Ver bloqueos futuros."""
    barbero_id = session["barbero_id"]
    bloqueos = obtener_bloqueos_barbero(barbero_id)
    return render_template("barbero/bloqueos.html", bloqueos=bloqueos)


@app.route("/barbero/bloqueos/crear", methods=["POST"])
@barbero_required
def barbero_crear_bloqueo():
    """Crear un bloqueo de horario."""
    barbero_id = session["barbero_id"]
    fecha = request.form.get("fecha", "").strip()
    hora_inicio = request.form.get("hora_inicio", "").strip()
    hora_fin = request.form.get("hora_fin", "").strip()
    motivo = request.form.get("motivo", "").strip()

    if not all([fecha, hora_inicio, hora_fin]):
        flash("Fecha, hora inicio y hora fin son obligatorios", "error")
        return redirect(url_for("barbero_bloqueos"))

    crear_bloqueo(barbero_id, fecha, hora_inicio, hora_fin, motivo)
    flash("Bloqueo creado", "exito")
    return redirect(url_for("barbero_bloqueos"))


@app.route("/barbero/bloqueos/<int:bloqueo_id>/eliminar", methods=["POST"])
@barbero_required
def barbero_eliminar_bloqueo(bloqueo_id):
    """Eliminar un bloqueo."""
    eliminar_bloqueo(bloqueo_id)
    flash("Bloqueo eliminado", "exito")
    return redirect(url_for("barbero_bloqueos"))


@app.route("/barbero/perfil", methods=["GET", "POST"])
@barbero_required
def barbero_perfil():
    """El barbero puede ver/editar su perfil y subir foto."""
    barbero_id = session["barbero_id"]
    barbero = obtener_barbero_cualquier_estado(barbero_id)

    if request.method == "POST":
        especialidad = request.form.get("especialidad", "").strip()
        experiencia = request.form.get("experiencia", "").strip()

        imagen = barbero["imagen"]
        if "imagen" in request.files:
            nueva_imagen = guardar_imagen(request.files["imagen"])
            if nueva_imagen:
                imagen = nueva_imagen

        actualizar_barbero(barbero_id, barbero["nombre"], especialidad, experiencia, imagen)
        flash("Perfil actualizado", "exito")
        return redirect(url_for("barbero_perfil"))

    return render_template("barbero/perfil.html", barbero=barbero)


# =============================================================================
# ARRANQUE
# =============================================================================

if __name__ == "__main__":
    app.run(debug=Config.DEBUG, host=Config.HOST, port=Config.PORT)
