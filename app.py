from flask import Flask, render_template, request, jsonify
from datetime import datetime, timedelta
import json

app = Flask(__name__)

# Datos de barberos
BARBEROS = [
    {
        "id": 1,
        "nombre": "Carlos Mendoza",
        "especialidad": "Cortes Clásicos & Barba",
        "experiencia": "15 años",
        "imagen": "https://images.unsplash.com/photo-1622286342621-4bd786c2447c?w=400"
    },
    {
        "id": 2,
        "nombre": "Andrés Silva",
        "especialidad": "Fade & Diseño",
        "experiencia": "12 años",
        "imagen": "https://images.unsplash.com/photo-1621605815971-fbc98d665033?w=400"
    },
    {
        "id": 3,
        "nombre": "Miguel Torres",
        "especialidad": "Cortes Ejecutivos",
        "experiencia": "18 años",
        "imagen": "https://images.unsplash.com/photo-1605497788044-5a32c7078486?w=400"
    }
]

# Almacenamiento temporal de citas (en producción usar base de datos)
citas_agendadas = []

@app.route('/')
def index():
    return render_template('index.html', barberos=BARBEROS)

@app.route('/calendario/<int:barbero_id>')
def calendario(barbero_id):
    barbero = next((b for b in BARBEROS if b['id'] == barbero_id), None)
    if not barbero:
        return "Barbero no encontrado", 404
    return render_template('calendario.html', barbero=barbero)

@app.route('/api/horarios/<int:barbero_id>/<fecha>')
def obtener_horarios(barbero_id, fecha):
    # Horarios disponibles de 9:00 AM a 7:00 PM
    horarios = []
    hora_inicio = 9
    hora_fin = 19
    
    for hora in range(hora_inicio, hora_fin):
        for minuto in [0, 30]:
            horario = f"{hora:02d}:{minuto:02d}"
            # Verificar si está ocupado
            ocupado = any(
                c['barbero_id'] == barbero_id and 
                c['fecha'] == fecha and 
                c['hora'] == horario 
                for c in citas_agendadas
            )
            horarios.append({
                'hora': horario,
                'disponible': not ocupado
            })
    
    return jsonify(horarios)

@app.route('/api/agendar', methods=['POST'])
def agendar_cita():
    data = request.json
    cita = {
        'barbero_id': data['barbero_id'],
        'fecha': data['fecha'],
        'hora': data['hora'],
        'cliente': data['cliente'],
        'telefono': data['telefono']
    }
    citas_agendadas.append(cita)
    return jsonify({'success': True, 'mensaje': 'Cita agendada exitosamente'})

if __name__ == '__main__':
    app.run(debug=True, host="127.0.0.1",port=5057)