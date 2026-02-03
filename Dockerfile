# 1. La base: Le decimos que empiece con una instalación de Python ligera (Linux)
FROM python:3.9-slim

# 2. Configuración: Le decimos a Python que no guarde archivos basura (.pyc)
# y que nos muestre los logs (print) inmediatamente en pantalla.
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# 3. La Carpeta: Creamos una carpeta llamada 'app' dentro de la caja.
WORKDIR /app

# 4. Los Ingredientes: Copiamos la lista de librerías necesarias.
COPY requirements.txt .

# 5. La Preparación: Docker descarga e instala OpenAI, Google, etc. AUTOMÁTICAMENTE.
RUN pip install --no-cache-dir -r requirements.txt

# 6. El Código: Copiamos todos tus archivos (.py) dentro de la caja.
COPY . .

# 7. El Disparador: Esto es lo más importante.
# Le decimos: "Cuando arranques, primero pasa los Tests. Si salen bien, ejecuta el programa".
CMD ["sh", "-c", "pytest tests/ && python main.py"]