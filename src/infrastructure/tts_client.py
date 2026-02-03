import os
import json
import base64
import requests
import re
from pathlib import Path
from google.oauth2 import service_account
from google.auth.transport.requests import Request

# --- CONFIGURACIÓN ---
# Al estar en src/infrastructure, buscamos las credenciales en la raíz
CREDENTIALS_PATH = os.path.abspath("mrwolf.json")
SCOPES = ["https://www.googleapis.com/auth/cloud-platform"]

def load_credentials():
    if not os.path.exists(CREDENTIALS_PATH):
        raise Exception(f"Archivo de credenciales no encontrado: {CREDENTIALS_PATH}")
    return service_account.Credentials.from_service_account_file(
        CREDENTIALS_PATH, scopes=SCOPES)

def extract_ssml(folder_path):
    content_path = os.path.join(folder_path, "content.js")
    with open(content_path, "r", encoding="utf-8") as f:
        content = f.read()
    match = re.search(r"const ssml = `([\s\S]*?)`;", content)
    if not match:
        raise ValueError(f"Formato SSML no encontrado en {content_path}")
    ssml = match.group(1).strip()
    if not (ssml.startswith("<speak>") and ssml.endswith("</speak>")):
        raise ValueError("SSML debe comenzar con <speak> y terminar con </speak>")
    return ssml

def synthesize_speech(credentials, ssml, folder_path):
    url = "https://texttospeech.googleapis.com/v1beta1/text:synthesize"
    if not credentials.valid:
        credentials.refresh(Request())
    
    headers = {
        "Authorization": f"Bearer {credentials.token}",
        "Content-Type": "application/json"
    }

    # Lógica de asignaturas científicas mantenida
    path_parts = str(folder_path).replace("\\", "/").split("/")
    es_cientifica = any(sigla in path_parts for sigla in ["MAT", "QUI"])   
    
    payload = {
        "input": {"ssml": ssml},
        "voice": {
            "languageCode": "ca-ES",
            "name": "ca-ES-Wavenet-B" if es_cientifica else "ca-ES-Standard-A",
            "ssmlGender": "NEUTRAL"
        },
        "audioConfig": {
            "audioEncoding": "MP3",
            "speakingRate": 0.92 if es_cientifica else 1.0,
            "pitch": -3.0 if es_cientifica else 0.0,
            "volumeGainDb": 2.0 if es_cientifica else 0.0,
            "effectsProfileId": ["headphone-class-device"] if es_cientifica else []
        },
        "enableTimePointing": ["SSML_MARK"]
    }

    response = requests.post(url, headers=headers, json=payload, timeout=30)
    response.raise_for_status()
    return response.json()

def save_results(data, folder_path):
    audio_path = os.path.join(folder_path, "audio.mp3")
    with open(audio_path, "wb") as f:
        f.write(base64.b64decode(data["audioContent"]))
    
    if "timepoints" in data:
        marks_path = os.path.join(folder_path, "marks.json")
        marks_data = {
            "marks": [
                {
                    "type": "MARK",
                    "value": tp["markName"],
                    "start": tp["timeSeconds"],
                    "end": tp["timeSeconds"]
                }
                for tp in data["timepoints"]
                if tp.get("markName", "").startswith("sub_")
            ]
        }
        with open(marks_path, "w", encoding="utf-8") as f:
            json.dump(marks_data, f, indent=2)
    return audio_path

def ja_esta_generat(folder_path):
    return (Path(folder_path) / "audio.mp3").exists() and (Path(folder_path) / "marks.json").exists()

# --- FUNCIÓN PRINCIPAL (EL WRAPPER AHORA ES INTERNO) ---

def generar_audio_google(output_dir="./output"):
    """Recorre carpetas y genera audio si no existe, usando la lógica de Google Cloud."""
    if not os.path.exists(CREDENTIALS_PATH):
        print(f"[ERROR] No se encuentran las credenciales en {CREDENTIALS_PATH}")
        return

    print("[🔐] Cargando credenciales de Google...")
    creds = load_credentials()

    carpetas_a_procesar = []
    for root, _, files in os.walk(output_dir):
        if "content.js" in files:
            if not ja_esta_generat(root):
                carpetas_a_procesar.append(root)
            else:
                print(f"[⏭️] Omitiendo (ya existe audio): {root}")

    if not carpetas_a_procesar:
        print("[✅] Todos los audios están al día.")
        return

    print(f"[INFO] Procesando {len(carpetas_a_procesar)} carpeta(s)...")

    for folder in carpetas_a_procesar:
        try:
            print(f"  [🔊] Sintetizando: {folder}")
            ssml = extract_ssml(folder)
            result = synthesize_speech(creds, ssml, folder)
            save_results(result, folder)
        except Exception as e:
            print(f"  [❌] Error en {folder}: {e}")

if __name__ == "__main__":
    # Permite ejecución directa para pruebas
    generar_audio_google()