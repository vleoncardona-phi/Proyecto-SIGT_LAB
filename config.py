"""
config.py - Parámetros centrales de SIGT-LAB.

Autores: Julián, Ana, Valeria, Emmanuel

Todos los módulos leen aquí la conexión a las bases de datos y el umbral
de multidrogorresistencia (MDR), para cambiarlos en un solo lugar.
Use help(config) para ver esta descripción.
"""

# --- MySQL y MongoDB (mismo nombre de base en ambos motores) ---
DB_HOST = "localhost"
DB_NAME = "ProF_Info120262"
DB_USER = "informatica1"
DB_PASS = "info2026_2"
MYSQL_PORT = 3306
MONGO_PORT = 27017

# --- Análisis: un cultivo es MDR si resiste a este número o más familias ---
UMBRAL_MDR = 3
