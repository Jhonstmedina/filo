"""
===============================================================================
FILO - The Cut of Kings
Integración con Google Calendar API
===============================================================================

Funciones:
    - crear_calendario_barbero()   → Crea calendar + comparte con barbero y admin
    - crear_evento_cita()          → Crea evento al agendar cita
    - eliminar_evento_cita()       → Elimina evento al cancelar cita
    - obtener_eventos()            → Lista eventos de un calendar (para panel)

Requiere:
    - Service Account JSON en credentials/
    - Google Calendar API habilitada en GCP
===============================================================================
"""

import os
import logging
from datetime import datetime, timedelta
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from config import Config

logger = logging.getLogger(__name__)

# Scopes necesarios
SCOPES = ["https://www.googleapis.com/auth/calendar"]

# Servicio de Calendar (singleton)
_service = None


def _get_service():
    """Obtiene o crea el servicio de Google Calendar."""
    global _service
    if _service:
        return _service

    creds_path = Config.GOOGLE_SERVICE_ACCOUNT_FILE
    if not os.path.exists(creds_path):
        logger.warning(f"Credenciales de Google no encontradas en {creds_path}. Calendar deshabilitado.")
        return None

    try:
        credentials = Credentials.from_service_account_file(creds_path, scopes=SCOPES)
        _service = build("calendar", "v3", credentials=credentials, cache_discovery=False)
        logger.info("Google Calendar API conectada exitosamente")
        return _service
    except Exception as e:
        logger.error(f"Error al conectar con Google Calendar: {e}")
        return None


def calendar_disponible():
    """Verifica si la integración con Calendar está disponible."""
    return _get_service() is not None


# =============================================================================
# CREAR CALENDARIO PARA BARBERO
# =============================================================================

def crear_calendario_barbero(nombre_barbero, email_barbero="", email_admin=""):
    """
    Crea un nuevo Google Calendar para un barbero.
    Lo comparte con el email del barbero y del admin.
    
    Retorna el calendar_id o None si falla.
    """
    service = _get_service()
    if not service:
        return None

    try:
        # Crear el calendario
        calendar_body = {
            "summary": f"FILO - {nombre_barbero}",
            "description": f"Agenda de citas de {nombre_barbero} en FILO Barbería",
            "timeZone": "America/Bogota",
        }
        created = service.calendars().insert(body=calendar_body).execute()
        calendar_id = created["id"]
        logger.info(f"Calendar creado para {nombre_barbero}: {calendar_id}")

        # Compartir con el barbero (si tiene email)
        if email_barbero:
            _compartir_calendario(service, calendar_id, email_barbero, "writer")

        # Compartir con el admin
        if email_admin:
            _compartir_calendario(service, calendar_id, email_admin, "writer")

        return calendar_id

    except HttpError as e:
        logger.error(f"Error al crear calendar para {nombre_barbero}: {e}")
        return None
    except Exception as e:
        logger.error(f"Error inesperado al crear calendar: {e}")
        return None


def _compartir_calendario(service, calendar_id, email, role="writer"):
    """Comparte un calendario con un email."""
    try:
        acl_body = {
            "role": role,
            "scope": {
                "type": "user",
                "value": email,
            },
        }
        service.acl().insert(calendarId=calendar_id, body=acl_body).execute()
        logger.info(f"Calendar {calendar_id} compartido con {email} ({role})")
    except HttpError as e:
        logger.warning(f"No se pudo compartir calendar con {email}: {e}")


# =============================================================================
# EVENTOS DE CITAS
# =============================================================================

def crear_evento_cita(calendar_id, fecha, hora, duracion_min, cliente, telefono,
                      servicio_nombre, barbero_nombre):
    """
    Crea un evento en Google Calendar para una cita.
    
    Retorna el evento_id o cadena vacía si falla.
    """
    service = _get_service()
    if not service or not calendar_id:
        return ""

    try:
        # Construir datetime de inicio y fin
        inicio_dt = datetime.strptime(f"{fecha} {hora}", "%Y-%m-%d %H:%M")
        fin_dt = inicio_dt + timedelta(minutes=duracion_min)

        event_body = {
            "summary": f"✂️ {cliente} - {servicio_nombre}",
            "description": (
                f"Cliente: {cliente}\n"
                f"Teléfono: {telefono}\n"
                f"Servicio: {servicio_nombre}\n"
                f"Duración: {duracion_min} min\n"
                f"Barbero: {barbero_nombre}\n"
                f"\n---\nAgendado desde FILO"
            ),
            "start": {
                "dateTime": inicio_dt.strftime("%Y-%m-%dT%H:%M:%S"),
                "timeZone": "America/Bogota",
            },
            "end": {
                "dateTime": fin_dt.strftime("%Y-%m-%dT%H:%M:%S"),
                "timeZone": "America/Bogota",
            },
            "reminders": {
                "useDefault": False,
                "overrides": [
                    {"method": "popup", "minutes": 30},
                ],
            },
            "colorId": "6",  # Naranja/dorado
        }

        evento = service.events().insert(calendarId=calendar_id, body=event_body).execute()
        evento_id = evento.get("id", "")
        logger.info(f"Evento creado: {evento_id} en calendar {calendar_id}")
        return evento_id

    except HttpError as e:
        logger.error(f"Error al crear evento en calendar {calendar_id}: {e}")
        return ""
    except Exception as e:
        logger.error(f"Error inesperado al crear evento: {e}")
        return ""


def eliminar_evento_cita(calendar_id, evento_id):
    """
    Elimina un evento de Google Calendar.
    Retorna True si se eliminó correctamente.
    """
    service = _get_service()
    if not service or not calendar_id or not evento_id:
        return False

    try:
        service.events().delete(calendarId=calendar_id, eventId=evento_id).execute()
        logger.info(f"Evento {evento_id} eliminado de calendar {calendar_id}")
        return True
    except HttpError as e:
        logger.warning(f"No se pudo eliminar evento {evento_id}: {e}")
        return False
    except Exception as e:
        logger.error(f"Error inesperado al eliminar evento: {e}")
        return False


# =============================================================================
# CONSULTAR EVENTOS (para panel)
# =============================================================================

def obtener_eventos(calendar_id, fecha_inicio, fecha_fin):
    """
    Obtiene eventos de un calendario entre dos fechas.
    Retorna lista de dicts o lista vacía si falla.
    """
    service = _get_service()
    if not service or not calendar_id:
        return []

    try:
        time_min = f"{fecha_inicio}T00:00:00-05:00"
        time_max = f"{fecha_fin}T23:59:59-05:00"

        result = service.events().list(
            calendarId=calendar_id,
            timeMin=time_min,
            timeMax=time_max,
            singleEvents=True,
            orderBy="startTime",
        ).execute()

        eventos = []
        for evento in result.get("items", []):
            eventos.append({
                "id": evento.get("id"),
                "titulo": evento.get("summary", ""),
                "descripcion": evento.get("description", ""),
                "inicio": evento.get("start", {}).get("dateTime", ""),
                "fin": evento.get("end", {}).get("dateTime", ""),
            })

        return eventos

    except HttpError as e:
        logger.error(f"Error al obtener eventos de {calendar_id}: {e}")
        return []
    except Exception as e:
        logger.error(f"Error inesperado al obtener eventos: {e}")
        return []