import sys
import os
import pytest

# Añadimos la ruta raíz para poder importar tus módulos
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.services.generate_content import limpiar_texto, validar_ssml, dividir_en_frases

# 1. TEST DE LIMPIEZA DE TEXTO (CATALÁN Y SÍMBOLOS)
def test_limpiar_texto_catalan():
    """Verifica que los apóstrofes rotos se arreglen"""
    input_text = "l ´ opció de l’empresa"
    expected = "l'opció de l'empresa"
    assert limpiar_texto(input_text) == expected

def test_limpiar_html_img():
    """Verifica que elimine etiquetas HTML peligrosas"""
    input_text = "Hola <img src='x'> mundo"
    # Tu función limpiar_texto elimina tags
    assert "Hola  mundo" in limpiar_texto(input_text)

# 2. TEST DE SEGURIDAD SSML
def test_validar_ssml_correcto():
    """Un SSML bien formado debe pasar"""
    ssml = '<speak><mark name="scene_1"/>Hola</speak>'
    assert validar_ssml(ssml) is True

def test_validar_ssml_incorrecto():
    """Un SSML sin cerrar debe fallar (Protección de costes)"""
    ssml = '<speak>Hola' # Falta el cierre
    assert validar_ssml(ssml) is False

# 3. TEST DE ESTRUCTURA DE EXPLICACIÓN
def test_dividir_frases():
    """Verifica que las explicaciones largas se corten para el audio"""
    # Usamos frases más largas para evitar que el algoritmo las agrupe por ser 'demasiado cortas'
    texto_largo = (
        "Aquesta és la primera frase detallada per al test. "
        "Aquí tenim una segona frase amb prou contingut per ser separada. "
        "I finalment una tercera frase extensa per confirmar la divisió correcta."
    )
    frases = dividir_en_frases(texto_largo)
    
    # Imprimimos para depurar si vuelve a fallar (solo se ve con pytest -s)
    print(f"DEBUG: Frases detectadas: {len(frases)}")
    
    assert len(frases) >= 3