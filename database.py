"""
===============================================================================
FILO - The Cut of Kings
Módulo de Base de Datos (SQLite)
===============================================================================

Tablas:
    - usuarios:          Login para admin y barberos (hash werkzeug)
    - barberos:          Catálogo de profesionales
    - servicios:         Servicios por barbero (incluye "Estilo libre")
    - horarios_barbero:  Disponibilidad semanal recurrente
    - bloqueos_horario:  Bloqueos puntuales (almuerzo, permisos, etc.)
    - citas:             Registro de agendamientos

Convenciones:
    - dia_semana: 0=Lunes, 1=Martes, ..., 5=Sábado, 6=Domingo
    - Horas: "HH:MM" (24h) | Fechas: "YYYY-MM-DD"
    - Precios en COP (admin) | Duraciones en minutos (barbero)
===============================================================================
"""

import sqlite3
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash, check_password_hash
from config import Config


# =============================================================================
# CONEXIÓN
# =============================================================================

def get_connection():
    """Conexión SQLite con row_factory, WAL mode y foreign keys."""
    conn = sqlite3.connect(Config.DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


# =============================================================================
# CREACIÓN DE TABLAS
# =============================================================================

def crear_tablas():
    """Crea todas las tablas si no existen."""
    conn = get_connection()
    conn.executescript("""

        -- =================================================================
        -- USUARIOS
        -- rol: 'admin' | 'barbero'
        -- barbero_id: NULL para admin, FK a barberos para barberos
        -- =================================================================
        CREATE TABLE IF NOT EXISTS usuarios (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            username        TEXT    NOT NULL UNIQUE,
            password_hash   TEXT    NOT NULL,
            nombre          TEXT    NOT NULL,
            rol             TEXT    NOT NULL CHECK(rol IN ('admin', 'barbero')),
            barbero_id      INTEGER,
            activo          INTEGER NOT NULL DEFAULT 1,
            created_at      TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (barbero_id) REFERENCES barberos(id) ON DELETE SET NULL
        );

        -- =================================================================
        -- BARBEROS
        -- activo: 0=pendiente, 1=activo, 2=deshabilitado
        -- =================================================================
        CREATE TABLE IF NOT EXISTS barberos (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre          TEXT    NOT NULL,
            especialidad    TEXT    NOT NULL,
            experiencia     TEXT    NOT NULL,
            imagen          TEXT    NOT NULL DEFAULT '',
            email           TEXT    NOT NULL DEFAULT '',
            calendar_id     TEXT    NOT NULL DEFAULT '',
            activo          INTEGER NOT NULL DEFAULT 0,
            created_at      TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
        );

        -- =================================================================
        -- SERVICIOS
        -- =================================================================
        CREATE TABLE IF NOT EXISTS servicios (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            barbero_id      INTEGER,
            nombre          TEXT    NOT NULL,
            descripcion     TEXT    NOT NULL DEFAULT '',
            duracion_min    INTEGER NOT NULL DEFAULT 30,
            precio          REAL    NOT NULL DEFAULT 0,
            es_estilo_libre INTEGER NOT NULL DEFAULT 0,
            es_global       INTEGER NOT NULL DEFAULT 0,
            activo          INTEGER NOT NULL DEFAULT 1,
            created_at      TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (barbero_id) REFERENCES barberos(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS barbero_servicios (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            barbero_id      INTEGER NOT NULL,
            servicio_id     INTEGER NOT NULL,
            FOREIGN KEY (barbero_id) REFERENCES barberos(id) ON DELETE CASCADE,
            FOREIGN KEY (servicio_id) REFERENCES servicios(id) ON DELETE CASCADE,
            UNIQUE(barbero_id, servicio_id)
        );
        -- =================================================================
        -- HORARIOS_BARBERO
        -- =================================================================
        CREATE TABLE IF NOT EXISTS horarios_barbero (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            barbero_id      INTEGER NOT NULL,
            dia_semana      INTEGER NOT NULL CHECK(dia_semana BETWEEN 0 AND 6),
            hora_inicio     TEXT    NOT NULL,
            hora_fin        TEXT    NOT NULL,
            activo          INTEGER NOT NULL DEFAULT 1,
            FOREIGN KEY (barbero_id) REFERENCES barberos(id) ON DELETE CASCADE
        );

        -- =================================================================
        -- BLOQUEOS_HORARIO
        -- =================================================================
        CREATE TABLE IF NOT EXISTS bloqueos_horario (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            barbero_id      INTEGER NOT NULL,
            fecha           TEXT    NOT NULL,
            hora_inicio     TEXT    NOT NULL,
            hora_fin        TEXT    NOT NULL,
            motivo          TEXT    NOT NULL DEFAULT '',
            created_at      TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (barbero_id) REFERENCES barberos(id) ON DELETE CASCADE
        );

        -- =================================================================
        -- CITAS
        -- =================================================================
        CREATE TABLE IF NOT EXISTS citas (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            barbero_id      INTEGER NOT NULL,
            servicio_id     INTEGER NOT NULL,
            fecha           TEXT    NOT NULL,
            hora            TEXT    NOT NULL,
            duracion_min    INTEGER NOT NULL,
            cliente         TEXT    NOT NULL,
            telefono        TEXT    NOT NULL,
            notas_cliente   TEXT    NOT NULL DEFAULT '',
            evento_calendar_id TEXT NOT NULL DEFAULT '',
            estado          TEXT    NOT NULL DEFAULT 'confirmada',
            created_at      TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (barbero_id) REFERENCES barberos(id) ON DELETE CASCADE,
            FOREIGN KEY (servicio_id) REFERENCES servicios(id) ON DELETE CASCADE
        );

        -- =================================================================
        -- ÍNDICES
        -- =================================================================
        CREATE INDEX IF NOT EXISTS idx_usuarios_username ON usuarios(username);
        CREATE INDEX IF NOT EXISTS idx_usuarios_barbero ON usuarios(barbero_id);
        CREATE INDEX IF NOT EXISTS idx_citas_barbero_fecha ON citas(barbero_id, fecha);
        CREATE INDEX IF NOT EXISTS idx_citas_estado ON citas(estado);
        CREATE INDEX IF NOT EXISTS idx_servicios_barbero ON servicios(barbero_id, activo);
        CREATE INDEX IF NOT EXISTS idx_barbero_servicios ON barbero_servicios(barbero_id);
        CREATE INDEX IF NOT EXISTS idx_horarios_barbero_dia ON horarios_barbero(barbero_id, dia_semana);
        CREATE INDEX IF NOT EXISTS idx_bloqueos_barbero_fecha ON bloqueos_horario(barbero_id, fecha);

    """)
    conn.commit()
    conn.close()


# =============================================================================
# SEEDS
# =============================================================================

def seed_admin():
    """Crea el usuario admin desde las variables de .env si no existe."""
    conn = get_connection()
    existe = conn.execute(
        "SELECT id FROM usuarios WHERE rol = 'admin' LIMIT 1"
    ).fetchone()

    if not existe:
        conn.execute(
            "INSERT INTO usuarios (username, password_hash, nombre, rol) "
            "VALUES (?, ?, ?, 'admin')",
            (
                Config.ADMIN_USERNAME,
                generate_password_hash(Config.ADMIN_PASSWORD),
                "Administrador FILO",
            )
        )
        conn.commit()
    conn.close()


def seed_barberos():
    """Inserta barberos de prueba si la tabla está vacía."""
    conn = get_connection()
    if conn.execute("SELECT COUNT(*) FROM barberos").fetchone()[0] > 0:
        conn.close()
        return

    barberos = [
        ("Carlos Mendoza", "Cortes Clásicos & Barba", "15 años",
         "https://images.unsplash.com/photo-1622286342621-4bd786c2447c?w=400", 1),
        ("Andrés Silva", "Fade & Diseño", "12 años",
         "https://images.unsplash.com/photo-1621605815971-fbc98d665033?w=400", 1),
        ("Miguel Torres", "Cortes Ejecutivos", "18 años",
         "https://images.unsplash.com/photo-1605497788044-5a32c7078486?w=400", 1),
    ]
    conn.executemany(
        "INSERT INTO barberos (nombre, especialidad, experiencia, imagen, activo) "
        "VALUES (?, ?, ?, ?, ?)", barberos
    )
    conn.commit()
    conn.close()


def seed_servicios():
    """Inserta servicios globales de prueba y los asigna a todos los barberos."""
    conn = get_connection()
    if conn.execute("SELECT COUNT(*) FROM servicios").fetchone()[0] > 0:
        conn.close()
        return

    servicios_base = [
        ("Corte clásico",    "Corte tradicional con tijera y máquina",          30, 35000, 0),
        ("Corte + barba",    "Corte completo con arreglo de barba",             45, 50000, 0),
        ("Afeitado clásico", "Afeitado con navaja y toalla caliente",           30, 30000, 0),
        ("Solo barba",       "Perfilado y arreglo de barba",                    20, 25000, 0),
        ("Estilo libre",     "Describe lo que necesitas y lo hacemos realidad", 45, 0,     1),
    ]

    servicio_ids = []
    for s in servicios_base:
        cursor = conn.execute(
            "INSERT INTO servicios "
            "(barbero_id, nombre, descripcion, duracion_min, precio, es_estilo_libre, es_global) "
            "VALUES (NULL, ?, ?, ?, ?, ?, 1)",
            s
        )
        servicio_ids.append(cursor.lastrowid)

    barberos = conn.execute("SELECT id FROM barberos WHERE activo = 1").fetchall()
    for barbero in barberos:
        for sid in servicio_ids:
            conn.execute(
                "INSERT OR IGNORE INTO barbero_servicios (barbero_id, servicio_id) VALUES (?, ?)",
                (barbero["id"], sid)
            )

    conn.commit()
    conn.close()

def seed_horarios():
    """Horarios por defecto: L-V 10:00-20:00, Sáb 09:00-21:00, Dom cerrado."""
    conn = get_connection()
    if conn.execute("SELECT COUNT(*) FROM horarios_barbero").fetchone()[0] > 0:
        conn.close()
        return

    barberos = conn.execute("SELECT id FROM barberos WHERE activo = 1").fetchall()
    for barbero in barberos:
        for dia in range(0, 5):
            conn.execute(
                "INSERT INTO horarios_barbero (barbero_id, dia_semana, hora_inicio, hora_fin) "
                "VALUES (?, ?, ?, ?)", (barbero["id"], dia, "10:00", "20:00")
            )
        conn.execute(
            "INSERT INTO horarios_barbero (barbero_id, dia_semana, hora_inicio, hora_fin) "
            "VALUES (?, ?, ?, ?)", (barbero["id"], 5, "09:00", "21:00")
        )
    conn.commit()
    conn.close()


def inicializar_db():
    """Inicialización completa: tablas + seeds."""
    crear_tablas()
    seed_admin()
    seed_barberos()
    seed_servicios()
    seed_horarios()


# =============================================================================
# USUARIOS / AUTH
# =============================================================================

def autenticar_usuario(username, password):
    """
    Verifica credenciales. Retorna dict del usuario si es válido, None si no.
    Solo usuarios activos pueden autenticarse.
    """
    conn = get_connection()
    user = conn.execute(
        "SELECT * FROM usuarios WHERE username = ? AND activo = 1",
        (username,)
    ).fetchone()
    conn.close()

    if user and check_password_hash(user["password_hash"], password):
        return dict(user)
    return None


def obtener_usuario(user_id):
    """Retorna un usuario por ID o None."""
    conn = get_connection()
    user = conn.execute(
        "SELECT * FROM usuarios WHERE id = ? AND activo = 1", (user_id,)
    ).fetchone()
    conn.close()
    return dict(user) if user else None


def crear_usuario_barbero(username, password, nombre, barbero_id):
    """
    Crea un usuario con rol 'barbero' vinculado a un barbero.
    Retorna el ID del usuario creado.
    """
    conn = get_connection()
    cursor = conn.execute(
        "INSERT INTO usuarios (username, password_hash, nombre, rol, barbero_id) "
        "VALUES (?, ?, ?, 'barbero', ?)",
        (username, generate_password_hash(password), nombre, barbero_id)
    )
    user_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return user_id


def username_existe(username):
    """Verifica si un username ya está en uso."""
    conn = get_connection()
    existe = conn.execute(
        "SELECT id FROM usuarios WHERE username = ?", (username,)
    ).fetchone()
    conn.close()
    return existe is not None


# =============================================================================
# BARBEROS — CRUD
# =============================================================================

def obtener_barberos():
    """Retorna todos los barberos activos."""
    conn = get_connection()
    rows = conn.execute("SELECT * FROM barberos WHERE activo = 1 ORDER BY id").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def obtener_todos_barberos():
    """Retorna TODOS los barberos (incluye pendientes y deshabilitados). Para admin."""
    conn = get_connection()
    rows = conn.execute("SELECT * FROM barberos ORDER BY activo DESC, id").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def obtener_barbero(barbero_id):
    """Retorna un barbero activo por ID, o None."""
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM barberos WHERE id = ? AND activo = 1", (barbero_id,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def obtener_barbero_cualquier_estado(barbero_id):
    """Retorna un barbero por ID sin importar estado. Para admin."""
    conn = get_connection()
    row = conn.execute("SELECT * FROM barberos WHERE id = ?", (barbero_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def crear_barbero(nombre, especialidad, experiencia, imagen="", email="", activo=0):
    """Crea un barbero. Por defecto queda pendiente (activo=0)."""
    conn = get_connection()
    cursor = conn.execute(
        "INSERT INTO barberos (nombre, especialidad, experiencia, imagen, email, activo) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (nombre, especialidad, experiencia, imagen, email, activo)
    )
    barbero_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return barbero_id


def actualizar_barbero(barbero_id, nombre, especialidad, experiencia, imagen):
    """Actualiza datos de un barbero."""
    conn = get_connection()
    conn.execute(
        "UPDATE barberos SET nombre=?, especialidad=?, experiencia=?, imagen=? WHERE id=?",
        (nombre, especialidad, experiencia, imagen, barbero_id)
    )
    conn.commit()
    conn.close()


def cambiar_estado_barbero(barbero_id, activo):
    """Cambia el estado de un barbero (0=pendiente, 1=activo, 2=deshabilitado)."""
    conn = get_connection()
    conn.execute("UPDATE barberos SET activo = ? WHERE id = ?", (activo, barbero_id))
    conn.commit()
    conn.close()

def asignar_calendar_id(barbero_id, calendar_id):
    """Guarda el calendar_id de Google Calendar para un barbero."""
    conn = get_connection()
    conn.execute("UPDATE barberos SET calendar_id = ? WHERE id = ?", (calendar_id, barbero_id))
    conn.commit()
    conn.close()

def eliminar_barbero(barbero_id):
    """Elimina un barbero y sus datos asociados (CASCADE)."""
    conn = get_connection()
    # También eliminar usuario vinculado
    conn.execute("DELETE FROM usuarios WHERE barbero_id = ?", (barbero_id,))
    conn.execute("DELETE FROM barberos WHERE id = ?", (barbero_id,))
    conn.commit()
    conn.close()


# =============================================================================
# SERVICIOS GLOBALES — CRUD (Admin)
# =============================================================================

def obtener_servicios_globales():
    """Todos los servicios globales (para admin)."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM servicios WHERE es_global = 1 ORDER BY activo DESC, nombre ASC"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def crear_servicio_global(nombre, descripcion, duracion_min, precio=0, es_estilo_libre=0):
    """Crea un servicio global (barbero_id=NULL, es_global=1)."""
    conn = get_connection()
    cursor = conn.execute(
        "INSERT INTO servicios (barbero_id, nombre, descripcion, duracion_min, precio, es_estilo_libre, es_global) "
        "VALUES (NULL, ?, ?, ?, ?, ?, 1)",
        (nombre, descripcion, duracion_min, precio, es_estilo_libre)
    )
    servicio_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return servicio_id


def actualizar_servicio_global(servicio_id, nombre, descripcion, duracion_min, precio):
    """Actualiza un servicio global."""
    conn = get_connection()
    conn.execute(
        "UPDATE servicios SET nombre=?, descripcion=?, duracion_min=?, precio=? "
        "WHERE id=? AND es_global=1",
        (nombre, descripcion, duracion_min, precio, servicio_id)
    )
    conn.commit()
    conn.close()


def eliminar_servicio_global(servicio_id):
    """Elimina un servicio global y sus asignaciones."""
    conn = get_connection()
    conn.execute("DELETE FROM barbero_servicios WHERE servicio_id = ?", (servicio_id,))
    conn.execute("DELETE FROM servicios WHERE id = ? AND es_global = 1", (servicio_id,))
    conn.commit()
    conn.close()


# =============================================================================
# ASIGNACIÓN DE SERVICIOS GLOBALES A BARBEROS
# =============================================================================

def asignar_servicio_a_barbero(barbero_id, servicio_id):
    """Asigna un servicio global a un barbero."""
    conn = get_connection()
    conn.execute(
        "INSERT OR IGNORE INTO barbero_servicios (barbero_id, servicio_id) VALUES (?, ?)",
        (barbero_id, servicio_id)
    )
    conn.commit()
    conn.close()


def desasignar_servicio_de_barbero(barbero_id, servicio_id):
    """Quita un servicio global de un barbero."""
    conn = get_connection()
    conn.execute(
        "DELETE FROM barbero_servicios WHERE barbero_id = ? AND servicio_id = ?",
        (barbero_id, servicio_id)
    )
    conn.commit()
    conn.close()


def obtener_ids_servicios_asignados(barbero_id):
    """Retorna set de IDs de servicios globales asignados a un barbero."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT servicio_id FROM barbero_servicios WHERE barbero_id = ?", (barbero_id,)
    ).fetchall()
    conn.close()
    return {r["servicio_id"] for r in rows}


def sincronizar_servicios_barbero(barbero_id, servicio_ids_nuevos):
    """Reemplaza las asignaciones de servicios globales de un barbero."""
    conn = get_connection()
    conn.execute("DELETE FROM barbero_servicios WHERE barbero_id = ?", (barbero_id,))
    for sid in servicio_ids_nuevos:
        conn.execute(
            "INSERT INTO barbero_servicios (barbero_id, servicio_id) VALUES (?, ?)",
            (barbero_id, sid)
        )
    conn.commit()
    conn.close()


# =============================================================================
# SERVICIOS POR BARBERO (público + gestión)
# =============================================================================

def obtener_servicios_barbero(barbero_id):
    """Servicios activos de un barbero: globales asignados + únicos propios."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT s.* FROM servicios s "
        "JOIN barbero_servicios bs ON s.id = bs.servicio_id "
        "WHERE bs.barbero_id = ? AND s.es_global = 1 AND s.activo = 1 "
        "UNION "
        "SELECT * FROM servicios "
        "WHERE barbero_id = ? AND es_global = 0 AND activo = 1 "
        "ORDER BY es_estilo_libre ASC, nombre ASC",
        (barbero_id, barbero_id)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def obtener_servicios_unicos_barbero(barbero_id):
    """Servicios únicos (no globales) de un barbero."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM servicios WHERE barbero_id = ? AND es_global = 0 "
        "ORDER BY activo DESC, nombre ASC", (barbero_id,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def obtener_todos_servicios_barbero(barbero_id):
    """Todos los servicios de un barbero (globales asignados + únicos). Para admin."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT s.*, 1 as es_asignado FROM servicios s "
        "JOIN barbero_servicios bs ON s.id = bs.servicio_id "
        "WHERE bs.barbero_id = ? AND s.es_global = 1 "
        "UNION "
        "SELECT *, 0 as es_asignado FROM servicios "
        "WHERE barbero_id = ? AND es_global = 0 "
        "ORDER BY es_estilo_libre ASC, nombre ASC",
        (barbero_id, barbero_id)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def obtener_servicio(servicio_id):
    """Retorna un servicio activo por ID, o None."""
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM servicios WHERE id = ? AND activo = 1", (servicio_id,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def obtener_servicio_cualquier_estado(servicio_id):
    """Retorna un servicio por ID sin importar estado."""
    conn = get_connection()
    row = conn.execute("SELECT * FROM servicios WHERE id = ?", (servicio_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def crear_servicio(barbero_id, nombre, descripcion, duracion_min, precio=0, es_estilo_libre=0):
    """Crea un servicio único para un barbero (es_global=0)."""
    conn = get_connection()
    cursor = conn.execute(
        "INSERT INTO servicios (barbero_id, nombre, descripcion, duracion_min, precio, es_estilo_libre, es_global) "
        "VALUES (?, ?, ?, ?, ?, ?, 0)",
        (barbero_id, nombre, descripcion, duracion_min, precio, es_estilo_libre)
    )
    servicio_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return servicio_id


def actualizar_servicio(servicio_id, nombre, descripcion, duracion_min, precio):
    """Actualiza un servicio (global o único)."""
    conn = get_connection()
    conn.execute(
        "UPDATE servicios SET nombre=?, descripcion=?, duracion_min=?, precio=? WHERE id=?",
        (nombre, descripcion, duracion_min, precio, servicio_id)
    )
    conn.commit()
    conn.close()


def cambiar_estado_servicio(servicio_id, activo):
    """Activa/desactiva un servicio."""
    conn = get_connection()
    conn.execute("UPDATE servicios SET activo = ? WHERE id = ?", (activo, servicio_id))
    conn.commit()
    conn.close()

# =============================================================================
# HORARIOS — CRUD
# =============================================================================

def obtener_horarios_barbero(barbero_id, dia_semana):
    """Rangos horarios activos de un barbero para un día."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM horarios_barbero "
        "WHERE barbero_id = ? AND dia_semana = ? AND activo = 1 ORDER BY hora_inicio",
        (barbero_id, dia_semana)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def obtener_todos_horarios_barbero(barbero_id):
    """Todos los horarios de un barbero (todos los días). Para gestión."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM horarios_barbero WHERE barbero_id = ? AND activo = 1 "
        "ORDER BY dia_semana, hora_inicio", (barbero_id,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def guardar_horarios_barbero(barbero_id, horarios):
    """
    Reemplaza todos los horarios de un barbero.
    horarios: lista de dicts [{dia_semana, hora_inicio, hora_fin}, ...]
    """
    conn = get_connection()
    conn.execute(
        "DELETE FROM horarios_barbero WHERE barbero_id = ?", (barbero_id,)
    )
    for h in horarios:
        conn.execute(
            "INSERT INTO horarios_barbero (barbero_id, dia_semana, hora_inicio, hora_fin) "
            "VALUES (?, ?, ?, ?)",
            (barbero_id, h["dia_semana"], h["hora_inicio"], h["hora_fin"])
        )
    conn.commit()
    conn.close()


# =============================================================================
# BLOQUEOS — CRUD
# =============================================================================

def obtener_bloqueos(barbero_id, fecha):
    """Bloqueos de un barbero para una fecha."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM bloqueos_horario WHERE barbero_id = ? AND fecha = ? ORDER BY hora_inicio",
        (barbero_id, fecha)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def obtener_bloqueos_barbero(barbero_id):
    """Todos los bloqueos futuros de un barbero. Para gestión."""
    conn = get_connection()
    hoy = datetime.now().strftime("%Y-%m-%d")
    rows = conn.execute(
        "SELECT * FROM bloqueos_horario WHERE barbero_id = ? AND fecha >= ? "
        "ORDER BY fecha, hora_inicio", (barbero_id, hoy)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def crear_bloqueo(barbero_id, fecha, hora_inicio, hora_fin, motivo=""):
    """Crea un bloqueo de horario."""
    conn = get_connection()
    cursor = conn.execute(
        "INSERT INTO bloqueos_horario (barbero_id, fecha, hora_inicio, hora_fin, motivo) "
        "VALUES (?, ?, ?, ?, ?)",
        (barbero_id, fecha, hora_inicio, hora_fin, motivo)
    )
    bloqueo_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return bloqueo_id


def eliminar_bloqueo(bloqueo_id):
    """Elimina un bloqueo."""
    conn = get_connection()
    conn.execute("DELETE FROM bloqueos_horario WHERE id = ?", (bloqueo_id,))
    conn.commit()
    conn.close()


# =============================================================================
# CITAS — CRUD
# =============================================================================

def obtener_citas_por_fecha(barbero_id, fecha):
    """Citas activas de un barbero en una fecha (para motor de disponibilidad)."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT hora, duracion_min FROM citas "
        "WHERE barbero_id = ? AND fecha = ? AND estado != 'cancelada' ORDER BY hora",
        (barbero_id, fecha)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def obtener_citas_detalladas(barbero_id, fecha):
    """Citas con detalle completo (para panel barbero/admin)."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT c.*, s.nombre as servicio_nombre, b.nombre as barbero_nombre "
        "FROM citas c "
        "JOIN servicios s ON c.servicio_id = s.id "
        "JOIN barberos b ON c.barbero_id = b.id "
        "WHERE c.barbero_id = ? AND c.fecha = ? "
        "ORDER BY c.hora",
        (barbero_id, fecha)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def obtener_todas_citas_fecha(fecha):
    """Todas las citas de todos los barberos en una fecha (para admin)."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT c.*, s.nombre as servicio_nombre, b.nombre as barbero_nombre "
        "FROM citas c "
        "JOIN servicios s ON c.servicio_id = s.id "
        "JOIN barberos b ON c.barbero_id = b.id "
        "WHERE c.fecha = ? ORDER BY c.hora",
        (fecha,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def obtener_citas_recientes(limite=20):
    """Últimas N citas (para dashboard admin)."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT c.*, s.nombre as servicio_nombre, b.nombre as barbero_nombre "
        "FROM citas c "
        "JOIN servicios s ON c.servicio_id = s.id "
        "JOIN barberos b ON c.barbero_id = b.id "
        "ORDER BY c.created_at DESC LIMIT ?",
        (limite,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def guardar_cita(barbero_id, servicio_id, fecha, hora, duracion_min,
                 cliente, telefono, notas_cliente="", evento_calendar_id=""):
    """Guarda una nueva cita. Retorna el ID creado."""
    conn = get_connection()
    cursor = conn.execute(
        "INSERT INTO citas "
        "(barbero_id, servicio_id, fecha, hora, duracion_min, cliente, telefono, notas_cliente, evento_calendar_id) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (barbero_id, servicio_id, fecha, hora, duracion_min, cliente, telefono, notas_cliente, evento_calendar_id)
    )
    cita_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return cita_id


def cancelar_cita(cita_id):
    """Cancela una cita confirmada."""
    conn = get_connection()
    cursor = conn.execute(
        "UPDATE citas SET estado = 'cancelada' WHERE id = ? AND estado = 'confirmada'",
        (cita_id,)
    )
    ok = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return ok

def obtener_cita(cita_id):
    """Retorna una cita por ID, o None."""
    conn = get_connection()
    row = conn.execute(
        "SELECT c.*, b.calendar_id as barbero_calendar_id "
        "FROM citas c JOIN barberos b ON c.barbero_id = b.id "
        "WHERE c.id = ?", (cita_id,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None
    
def completar_cita(cita_id):
    """Marca una cita como completada."""
    conn = get_connection()
    cursor = conn.execute(
        "UPDATE citas SET estado = 'completada' WHERE id = ? AND estado = 'confirmada'",
        (cita_id,)
    )
    ok = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return ok


# =============================================================================
# ESTADÍSTICAS (admin)
# =============================================================================

def obtener_estadisticas():
    """Estadísticas generales para el dashboard admin."""
    conn = get_connection()

    hoy = datetime.now().strftime("%Y-%m-%d")

    stats = {
        "total_barberos": conn.execute(
            "SELECT COUNT(*) FROM barberos WHERE activo = 1"
        ).fetchone()[0],
        "barberos_pendientes": conn.execute(
            "SELECT COUNT(*) FROM barberos WHERE activo = 0"
        ).fetchone()[0],
        "citas_hoy": conn.execute(
            "SELECT COUNT(*) FROM citas WHERE fecha = ? AND estado = 'confirmada'", (hoy,)
        ).fetchone()[0],
        "citas_total": conn.execute(
            "SELECT COUNT(*) FROM citas"
        ).fetchone()[0],
        "citas_completadas": conn.execute(
            "SELECT COUNT(*) FROM citas WHERE estado = 'completada'"
        ).fetchone()[0],
        "citas_canceladas": conn.execute(
            "SELECT COUNT(*) FROM citas WHERE estado = 'cancelada'"
        ).fetchone()[0],
    }

    conn.close()
    return stats


# =============================================================================
# MOTOR DE DISPONIBILIDAD
# =============================================================================

def _generar_slots(hora_inicio_str, hora_fin_str, intervalo_min):
    """Genera lista de slots entre hora_inicio y hora_fin."""
    slots = []
    actual = datetime.strptime(hora_inicio_str, "%H:%M")
    fin = datetime.strptime(hora_fin_str, "%H:%M")
    while actual < fin:
        slots.append(actual.strftime("%H:%M"))
        actual += timedelta(minutes=intervalo_min)
    return slots


def _hay_colision(slot_str, duracion_min, rangos, campo_inicio="hora_inicio", campo_fin="hora_fin"):
    """Verifica si un slot colisiona con algún rango."""
    slot_inicio = datetime.strptime(slot_str, "%H:%M")
    slot_fin = slot_inicio + timedelta(minutes=duracion_min)

    for rango in rangos:
        if campo_inicio == "hora":
            rango_inicio = datetime.strptime(rango["hora"], "%H:%M")
            rango_fin = rango_inicio + timedelta(minutes=rango["duracion_min"])
        else:
            rango_inicio = datetime.strptime(rango[campo_inicio], "%H:%M")
            rango_fin = datetime.strptime(rango[campo_fin], "%H:%M")

        if slot_inicio < rango_fin and slot_fin > rango_inicio:
            return True
    return False


def obtener_horarios_disponibles(barbero_id, fecha, duracion_min):
    """
    Motor principal. Calcula slots disponibles considerando:
    horarios semanales + duración servicio + bloqueos + citas existentes.
    """
    fecha_obj = datetime.strptime(fecha, "%Y-%m-%d")
    dia_semana = fecha_obj.weekday()

    horarios = obtener_horarios_barbero(barbero_id, dia_semana)
    if not horarios:
        return []

    bloqueos = obtener_bloqueos(barbero_id, fecha)
    citas = obtener_citas_por_fecha(barbero_id, fecha)

    intervalo = Config.INTERVALO_MINUTOS
    resultado = []

    for horario in horarios:
        slots = _generar_slots(horario["hora_inicio"], horario["hora_fin"], intervalo)
        for slot in slots:
            slot_dt = datetime.strptime(slot, "%H:%M")
            cierre_dt = datetime.strptime(horario["hora_fin"], "%H:%M")
            if (slot_dt + timedelta(minutes=duracion_min)) > cierre_dt:
                continue

            bloqueado = _hay_colision(slot, duracion_min, bloqueos)
            ocupado = _hay_colision(slot, duracion_min, citas, campo_inicio="hora")

            resultado.append({
                "hora": slot,
                "disponible": not bloqueado and not ocupado
            })

    return resultado