from fastapi import FastAPI
from pydantic import BaseModel
from google.cloud import firestore
import google.generativeai as genai
import os

# ---------- CONFIGURAR GEMINI ----------
os.environ["GOOGLE_API_KEY"] = "AIzaSyCB6hNTu4zgYAzorZgXjfqRA2jAr-Sfoeo" 
genai.configure(api_key=os.environ["GOOGLE_API_KEY"]) 
model = genai.GenerativeModel("models/gemini-2.5-flash")

# ---------- CONFIGURAR FIRESTORE ----------
db = firestore.Client.from_service_account_json("firebase_config.json")

# ---------- APP FASTAPI ----------
app = FastAPI(title="DracoFocus AI Evaluator")

# ---------- ESTRUCTURA DEL REQUEST ----------
#Cómo debe de venir el json desde la app Android.
class Respuesta(BaseModel):
    user_id: str
    leccion_id: str
    codigo: str

# ---------- ENDPOINT PARA EVALUAR RESPUESTA ----------
@app.post("/evaluar")
def evaluar_respuesta(respuesta: Respuesta):
    # 1️⃣ Recuperar respuesta del usuario
    user_code = respuesta.codigo
    leccion_id = respuesta.leccion_id

    # 2️⃣ Definir respuesta esperada (podrías luego leer esto de Firestore o un JSON)
    respuestas_correctas = {
        "decisiones_de_fuego": """
def decisiones_de_fuego(temp):
    if temp > 30:
        print("Draco vuela hacia la sombra")
    else:
        print("Draco enciende su fuego para calentarse")
""","vuelo_infinito":"""
energia = 100  
for intento in range(1, 6):  
    print(f"Vuelo {intento}")
    energia -= 20  
    if energia < 20: 
        break
""",
        "el_libro_de_tareas": """
tareas = ['estudiar', 'volar', 'descansar', 'tomar café']
for i, tarea in enumerate(tareas, 1):
    print(i, tarea)
"""
    }

    respuesta_correcta = respuestas_correctas.get(leccion_id, "")

    # 3️⃣ Pedir a Gemini que compare y corrija
    prompt = f"""
Eres un profesor amable que corrige ejercicios de programación en Python.
Analiza el siguiente código del estudiante y compáralo con la respuesta correcta.

EJERCICIO: {leccion_id}
CÓDIGO DEL ESTUDIANTE:
{user_code}

CÓDIGO CORRECTO:
{respuesta_correcta}

Indica:
1. Si el código del estudiante es correcto o no.
2. Qué debe mejorar si está incorrecto.
3. Un mensaje de motivación corto.
Responde en formato JSON con las claves: correcto (true/false), retroalimentacion, mensaje.
"""

#Enviar el prompt al modelo
    respuesta_ai = model.generate_content(prompt)
    texto = respuesta_ai.text.strip()

    # 4️⃣ Guardar feedback en Firestore
    feedback_doc = {
        "user_id": respuesta.user_id,
        "leccion_id": leccion_id,
        "codigo_usuario": user_code,
        "feedback_ai": texto,
    }
    db.collection("feedback_lecciones").add(feedback_doc)

    # 5️⃣ Si el código fue correcto, actualiza progreso del usuario
    if '"correcto": true' in texto.lower():
        progreso_ref = db.collection("progreso_usuarios").document(respuesta.user_id)
        progreso_ref.set({"lecciones_completadas": firestore.Increment(1)}, merge=True)

    return {"resultado": texto}
