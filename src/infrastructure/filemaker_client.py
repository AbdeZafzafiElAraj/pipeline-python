import os
import requests
import urllib3
from dotenv import load_dotenv

# Deshabilitar avisos de certificados no verificados (solo si es necesario)
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Cargar variables desde el archivo .env
load_dotenv()

# Configuración 
host = os.getenv("FM_HOST")
database = os.getenv("FM_DATABASE")
layout = os.getenv("FM_LAYOUT")
usuario = os.getenv("FM_USER")
password = os.getenv("FM_PASSWORD")

def autenticar():
    url = f"https://{host}/fmi/data/v1/databases/{database}/sessions"
    headers = {
        "Content-Type": "application/json"
    }
    r = requests.post(url, auth=(usuario, password), headers=headers, verify=False)
    r.raise_for_status()
    token = r.json()["response"]["token"]
    return token


def obtener_registros(token, lote=10, max_registros= 10 ): #float("inf")):
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    todos = []
    offset = 0

    while offset < max_registros:
        print(f"[🔄] Descargando registros {offset} - {offset + lote}...")

        if offset == 0:
            url = f"https://{host}/fmi/data/v1/databases/{database}/layouts/{layout}/records?_limit={lote}"
        else:
            url = f"https://{host}/fmi/data/v1/databases/{database}/layouts/{layout}/records?_limit={lote}&_offset={offset}"


        r = requests.get(url, headers=headers, verify=False, timeout=180)

        if r.status_code == 401:
            raise Exception("🔒 Token expirado o inválido.")
        if r.status_code == 400:
            error_details = r.json().get("messages", [])
            print(f"❌ Error 400: {error_details}")
            break

        r.raise_for_status()
        data = r.json().get("response", {}).get("data", [])

        if not data:
            print("[ℹ️] No hay más registros disponibles.")
            break

        todos.extend([reg["fieldData"] for reg in data])

        if len(data) < lote:
            break

        offset += lote

    return todos
