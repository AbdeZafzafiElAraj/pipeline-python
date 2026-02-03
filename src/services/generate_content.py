
import re
import html
import unicodedata
import logging
import os
from typing import List, Dict
from dotenv import load_dotenv

# Carregar variables del .env
load_dotenv()

# Configurar el logger
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# Configuraciones comunes
CORRECCIONES_CATALANES = {
    "lopció": "l'opció",
    "lempresa": "l'empresa",
    "lactivitat": "l'activitat",
    "linforme": "l'informe",
    "lestudiant": "l'estudiant",
    "lassignatura": "l'assignatura",
    "lobjectiu": "l'objectiu",
    "dexistències": "d'existències",
    "dexplotació": "d'explotació",
    "dany": "d'any",
    "dempresa": "d'empresa",
    "l'immovil": "l'immobilitzat",
    "l'immovil.": "l'immobilitzat.",
    "immovil": "immobilitzat"
}

CARACTERES_REEMPLAZAR = {
    "¶": "", "“": '"', "”": '"', "´": "'", "": " ",
    "‘": "'", "’": "'", "–": "-", "—": "-", "…": "..."
}

APOSTROFES = [
    (re.compile(r"\bl\s*['´‘']\s*(\w)"), r"l'\1"),
    (re.compile(r"\bd\s*['´‘']\s*(\w)"), r"d'\1"),
    (re.compile(r"\bn\s*['´‘']\s*(\w)"), r"n'\1"),
    (re.compile(r"\bs\s*['´‘']\s*(\w)"), r"s'\1"),
    (re.compile(r"\bm\s*['´‘']\s*(\w)"), r"m'\1")
]

# Funciones auxiliares comunes
def _normalizar_texto_basico(texto: str) -> str:
    """Funcion interna para normalizacion basica de texto"""
    if not texto:
        return ""
    
    texto = html.unescape(texto)
    
    for original, nuevo in CARACTERES_REEMPLAZAR.items():
        texto = texto.replace(original, nuevo)
    
    texto = unicodedata.normalize("NFC", texto)
    
    for patron, reemplazo in APOSTROFES:
        texto = patron.sub(reemplazo, texto)
    
    for incorrecta, correcta in CORRECCIONES_CATALANES.items():
        texto = re.sub(rf"\b{re.escape(incorrecta)}\b", correcta, texto, flags=re.IGNORECASE)
    
    texto = re.sub(r"\s+([.,;:!?])", r"\1", texto)
    texto = re.sub(r"([.,;:!?])(?!\s|$)", r"\1 ", texto)
    texto = re.sub(r"\s+", " ", texto).strip()
    
    return texto

def limpiar_texto(texto: str) -> str:
    """Limpia texto basico"""
    if not texto:
        return ""
    
    # Proteger terminos entre comillas
    terminos_protegidos = re.findall(r'"[^"]+"', texto)
    for i, term in enumerate(terminos_protegidos):
        texto = texto.replace(term, f"__PROTECTED_{i}__")
    
    texto = _normalizar_texto_basico(texto)
    
    # Restaurar terminos protegidos
    for i, term in enumerate(terminos_protegidos):
        texto = texto.replace(f"__PROTECTED_{i}__", term)
    
    texto = re.sub(r'<[^>]+>', '', texto)
    return texto

def limpiar_texto_para_ssml(texto: str) -> str:
    """Limpia texto para SSML (mas agresivo)"""
    if not texto:
        return ""
    
    texto = re.sub(r'<[^>]+>', '', texto)
    texto = _normalizar_texto_basico(texto)
    texto = re.sub(r'<[^>]+>', '', texto)  # Doble check para HTML
    
    return texto

def dividir_en_frases(texto: str, max_palabras: int = 14) -> List[str]:
    """Divide texto en frases"""
    if not texto:
        return []
    
    texto = limpiar_texto(texto)
    frases_brutes = re.split(r'(?<=[.!?])\s+', texto)
    frases_resultat = []
    
    for frase in frases_brutes:
        subfrases = re.split(r'(?<=[,;:])\s+', frase)
        for sub in subfrases:
            palabras = sub.split()
            if not palabras:
                continue
            if len(palabras) <= max_palabras:
                frases_resultat.append(sub.strip())
            else:
                for i in range(0, len(palabras), max_palabras):
                    fragment = ' '.join(palabras[i:i + max_palabras])
                    frases_resultat.append(fragment.strip())
    
    # Combinar fragments muy cortos
    agrupadas = []
    i = 0
    while i < len(frases_resultat):
        actual = frases_resultat[i]
        if len(actual.split()) <= 3 and i + 1 < len(frases_resultat):
            combinada = f"{actual} {frases_resultat[i + 1]}"
            agrupadas.append(combinada.strip())
            i += 2
        else:
            agrupadas.append(actual)
            i += 1
    
    # Filtrar y eliminar duplicados
    final = []
    vistos = set()
    for frase in agrupadas:
        frase = frase.strip()
        if (frase and len(frase) > 1 and 
            frase not in {".", "...", ",", ";", ":"} and
            not re.match(r"^[.,;:!?]+$", frase) and
            frase not in vistos):
            final.append(frase)
            vistos.add(frase)
    
    return final

def eliminar_imgs(text: str) -> str:
    """Elimina etiquetas img"""
    return re.sub(r'<img[^>]+>', '', text, flags=re.IGNORECASE)

def generar_explicacion_automatica(registro: Dict) -> str:
    """Genera explicacion con ChatGPT"""
    try:
        pregunta = limpiar_texto(registro.get("Question_CAT", ""))
        opciones = {
            letra: limpiar_texto(registro.get(f"Opcion{letra}_CAT", ""))
            for letra in "ABCD"
        }
        respuesta = registro.get("Answer", "").strip().upper()
        
        if not pregunta or respuesta not in opciones:
            return ""
        
        prompt = (
            f"La següent pregunta té quatre opcions. Explica per què l'opció {respuesta} és la correcta.\n\n"
            f"Pregunta: {pregunta}\n"
            f"Opció A: {opciones['A']}\n"
            f"Opció B: {opciones['B']}\n"
            f"Opció C: {opciones['C']}\n"
            f"Opció D: {opciones['D']}\n\n"
            f"Explicació en català:"
        )
        
        from openai import OpenAI
        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        
        respuesta_api = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.6,
            max_tokens=350
        )
        return respuesta_api.choices[0].message.content.strip()
        
    except Exception as e:
        logger.error(f"Error ChatGPT: {e}")
        return ""

def validar_registro(registro: Dict) -> bool:
    """Valida registro"""
    SIGLAS_PERMITIDAS = {"ECO"}
    siglas = registro.get("SIGLAS", "").strip().upper()
    
    if siglas and siglas not in SIGLAS_PERMITIDAS:
        print(f"[⏭️] Assignatura exclosa: {siglas}")
        return False
    
    if not registro.get("ASIGNATURA_CAT"):
        registro["ASIGNATURA_CAT"] = "Sense assignatura"
    
    errores = []
    
    # Campos requeridos
    campos_requeridos = [
        ("Question_CAT", "QUESTION_CAT"),
        ("OpcionA_CAT", "OPCIONA_CAT"),
        ("OpcionB_CAT", "OPCIONB_CAT")
    ]
    
    for campo, nombre in campos_requeridos:
        if not registro.get(campo):
            errores.append(f"⚠️ Falta {nombre}")
    
    # Generar explicacion si falta
    if not registro.get("EXPLICACION_CAT"):
        explicacion = generar_explicacion_automatica(registro)
        if explicacion:
            registro["EXPLICACION_CAT"] = explicacion
            logger.info("✅ Explicació generada correctament.")
        else:
            errores.append("⚠️ Falta EXPLICACION_CAT")
    
    if errores:
        serial = registro.get('Serial', '[sense serial]')
        print(f"[⚠️ VALIDACIÓ] Errors en el registre {serial}:")
        for e in errores:
            print(f"   - {e}")
        return False
    
    return True

def _procesar_imagenes(enunciado_original: str, siglas: str) -> str:
    """Procesa imagenes en el enunciado"""
    if not enunciado_original or "<img" not in enunciado_original:
        return eliminar_imgs(enunciado_original)
    
    try:
        siglas_clean = siglas.strip().upper()
        
        if siglas_clean in {"HIS", "HISAR", "FUNAR"}:
            parts = re.split(r'</img>|<img[^>]+>', enunciado_original, flags=re.IGNORECASE)
            text_despues = " ".join(p.strip() for p in parts[1:] if p.strip())
            return f"Aquesta pregunta mostra una imatge visual. {text_despues.strip()}"
        else:
            return eliminar_imgs(enunciado_original)
    except Exception as e:
        logger.error(f"Error procesando imagen: {e}")
        return eliminar_imgs(enunciado_original)

def generar_ssml(registro: Dict) -> str:
    """Genera SSML"""
    siglas = registro.get("SIGLAS", "").upper()
    
    # Usar limpieza simple para todos
    func_limpieza = limpiar_texto_para_ssml
    
    # Procesar enunciado
    enunciado_original = registro.get("Question_CAT", "Sense enunciat")
    tema = registro.get("TEMA_CAT", "")
    
    # Manejar imagenes
    enunciado = _procesar_imagenes(enunciado_original, siglas)
    enunciado = func_limpieza(enunciado)
    
    # Fallback si vacio
    if not enunciado.strip():
        tema_texto = tema if tema else 'art visual'
        enunciado = f"Pregunta sobre {tema_texto}."
    elif len(enunciado.split()) < 3:
        tema_texto = tema if tema else 'art'
        enunciado = f"Pregunta sobre {tema_texto}. {enunciado}"
    
    # Procesar opciones
    opciones_ssml = {}
    for letra in "ABCD":
        opcion = registro.get(f"Opcion{letra}_CAT", "")
        opcion_limpia = func_limpieza(re.sub(r'<[^>]+>', '', opcion))
        opciones_ssml[letra] = opcion_limpia
    
    # Procesar explicacion
    explicacion = func_limpieza(registro.get("EXPLICACION_CAT", ""))
    
    # Dividir en frases y filtrar redundancias
    frases_explicacion = dividir_en_frases(explicacion)
    frases_filtradas = [
        f for f in frases_explicacion
        if not re.match(r"^(La resposta correcta|Per tant|l'única opció)", f, re.IGNORECASE)
    ]
    
    respuesta = registro.get("Answer", "").upper()
    
    # Construir SSML
    ssml_parts = ['<speak>']
    sub_index = 1
    
    def marca_sub():
        nonlocal sub_index
        marca = f'<mark name="sub_{sub_index}"/>'
        sub_index += 1
        return marca
    
    def agregar_seccion(escena: str, prefijo: str, texto: str):
        frases = dividir_en_frases(texto)
        if not frases:
            return
        
        primera = f"{prefijo} {frases[0]}" if prefijo else frases[0]
        ssml_parts.append(f'  <mark name="{escena}"/>{marca_sub()} {primera}')
        
        for frase in frases[1:]:
            ssml_parts.append(f'  {marca_sub()}{frase}')
            
        ssml_parts.append('  <break time="700ms"/>')
    
    # Agregar secciones
    agregar_seccion("scene_question", "", enunciado)
    
    for letra in "ABCD":
        agregar_seccion(f"scene_option{letra}", f"Opció {letra}:", opciones_ssml[letra])
    
    agregar_seccion("scene_correct", "", f"La resposta correcta és l'opció {respuesta}.")
    
    if frases_filtradas:
        ssml_parts.append(f'  <mark name="scene_explanation"/>{marca_sub()} {frases_filtradas[0]}')
        for frase in frases_filtradas[1:]:
            ssml_parts.append(f'  {marca_sub()}{frase}')
        ssml_parts.append('  <break time="700ms"/>')
    
    ssml_parts.append('</speak>')
    ssml = '\n'.join(ssml_parts)
    
    return ssml if validar_ssml(ssml) else f'<speak><mark name="scene_error"/>Contingut invàlid per al registre {registro.get("Serial", "")}.</speak>'

def validar_ssml(ssml: str) -> bool:
    """Valida SSML"""
    try:
        if not ssml.startswith("<speak>") or not ssml.endswith("</speak>"):
            logger.error("SSML mal formado")
            return False
        
        for match in re.findall(r'<mark name="([^"]*)"\s*/>', ssml):
            if not match.strip():
                return False
        
        if re.search(r'<\/?(p|h\d|div|span|img)[^>]*>', ssml, re.IGNORECASE):
            return False
        
        if re.search(r'<mark name="sub_\d+"\s*/>\s*[.,;:!?]*\s*<', ssml):
            return False
        
        return True
    except Exception as e:
        logger.error(f"Error validando SSML: {e}")
        return False

def escapar_per_javascript(text: str) -> str:
    """Escapa texto para JavaScript"""
    if not text:
        return ""
    return text.replace("\\", "\\\\").replace("`", "\\`").replace("${", "\\${")

def generar_archivo_content(registro: Dict, plantilla_path: str, output_dir: str) -> bool:
    """Genera archivo content.js"""
    try:
        with open(plantilla_path, 'r', encoding='utf-8') as f:
            plantilla = f.read()
        
        # Procesar datos
        datos = {
            "asignatura": limpiar_texto(registro.get("ASIGNATURA_CAT", "")),
            "tema": limpiar_texto(registro.get("TEMA_CAT", "")),
            "enunciado": limpiar_texto(registro.get("Question_CAT", "")),
            "opciones": {
                "A": limpiar_texto(registro.get("OpcionA_CAT", "")),
                "B": limpiar_texto(registro.get("OpcionB_CAT", "")),
                "C": limpiar_texto(registro.get("OpcionC_CAT", "")),
                "D": limpiar_texto(registro.get("OpcionD_CAT", ""))
            },
            "respuesta": registro.get("Answer", ""),
            "explicacion": limpiar_texto(registro.get("EXPLICACION_CAT", ""))
        }
        
        # Generar SSML
        ssml = generar_ssml(registro)
        
        # Generar parrafos de explicacion
        frases_explicacion = dividir_en_frases(datos["explicacion"], max_palabras=25)
        explicacion_html = "\n".join(
            f'      <p class="question">{frase}</p>' 
            for frase in frases_explicacion
        )
        
        # Reemplazar en plantilla
        replacements = {
            "{{ASIGNATURA}}": escapar_per_javascript(datos["asignatura"]),
            "{{TEMA}}": escapar_per_javascript(datos["tema"]),
            "{{SERIAL}}": registro.get("Serial", ""),
            "{{SIGLAS}}": registro.get("SIGLAS", ""),
            "{{ENUNCIADO}}": escapar_per_javascript(datos["enunciado"]),
            "{{OPCIONA}}": escapar_per_javascript(datos["opciones"]["A"]),
            "{{OPCIONB}}": escapar_per_javascript(datos["opciones"]["B"]),
            "{{OPCIONC}}": escapar_per_javascript(datos["opciones"]["C"]),
            "{{OPCIOND}}": escapar_per_javascript(datos["opciones"]["D"]),
            "{{OPCION_CORRECTA}}": datos["respuesta"],
            "{{TEXTO_OPCION_CORRECTA}}": escapar_per_javascript(datos["opciones"].get(datos["respuesta"], "")),
            "{{EXPLICACION}}": escapar_per_javascript(datos["explicacion"]),
            "{{EXPLICACION_PARRAFOS}}": escapar_per_javascript(explicacion_html),
            "{{SSML}}": ssml
        }
        
        for placeholder, value in replacements.items():
            plantilla = plantilla.replace(placeholder, str(value) if value is not None else "")
        
        # Crear directorio y archivo
        os.makedirs(output_dir, exist_ok=True)
        ruta_content = os.path.join(output_dir, 'content.js')
        
        with open(ruta_content, 'w', encoding='utf-8') as f:
            f.write(plantilla)
        
        logger.info(f"Archivo generado: {ruta_content}")
        return True
        
    except Exception as e:
        logger.error(f"Error al generar archivo: {e}")
        return False

if __name__ == "__main__":
    logger.info("Módulo de generación de contenido listo")