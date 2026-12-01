# SIGT-LAB — Sistema de Gestión, Trazabilidad Microbiológica y Análisis de Resistencia Antimicrobiana

Realizado por: 
- Ana Sofía Blandón
- Julián Naranjo
- Emmanuel Agredo
- Valeria Leon

**SIGT-LAB** es una aplicación de consola hecha en Python para el proyecto final de Informática 1. La idea del proyecto es simular cómo un laboratorio de microbiología clínica lleva el control de sus muestras bacteriológicas, cultivos y antibiogramas, utilizando dos tipos de bases de datos. Es una aplicación pensada para organizar la información de una forma mucho más eficiente y simular la situación que se puede presentar en un laboratorio clínico; incluyendo un sistema de alertas y clasificación de bacterias multirresistentes a antibióticos. 

---

## ¿Qué hace el sistema?

El programa divide la información según su naturaleza para mantener todo ordenado y trazable:

- **MySQL (datos estructurados):** guarda la información fija y relacional del laboratorio: administradores, usuarios/bacteriólogos, pacientes, muestras/cultivos y los resultados de los antibiogramas (con su CMI en µg/mL).
- **MongoDB (datos desestructurados):** almacena todo lo que varía más de un caso a otro, vinculado mediante el mismo `id_muestra`:
  - `notas_microbiologia`: observaciones al microscopio, morfología de colonia, hemólisis y etiquetas.
  - `archivos_adjuntos`: rutas y metadatos de imágenes de tinciones de Gram, placas o capturas.
  - `telemetria_incubadora`: lecturas de temperatura (°C), CO₂ (%), humedad y crecimiento por horas de incubación.
- **Archivos locales (CSV, JSON, TXT y XML):**
  - `usuarios_credenciales.csv` maneja las credenciales iniciales de acceso y el registro de ingresos.
  - Exportación de reportes epidemiológicos en **JSON**, resúmenes legibles en **TXT** y generación/lectura de órdenes de laboratorio simplificadas en **XML** (basadas en el estándar HL7/FHIR).

### Roles de usuario
Al entrar, el menú cambia según el rol con el que inicies sesión:
- **Administrador (Jefe de Laboratorio):** gestión completa (CRUD) de administradores, bacteriólogos, registros de cultivos y archivos/auditoría.
- **Bacteriólogo / Analista:** registro de pacientes, muestras, cultivos y antibiogramas; carga de notas, adjuntos y telemetría en MongoDB; búsquedas filtradas (por microorganismo, servicio hospitalario o tipo de muestra) y exportación de reportes.

### Análisis automático y alerta MDR
- **Interpretación de CMI:** el sistema clasifica automáticamente cada antibiótico como *Sensible (S)*, *Intermedio (I)* o *Resistente (R)* usando puntos de corte de referencia basados en **CLSI M100 (edición 36, 2026)**.
- **Detección de superbacterias (MDR):** si un mismo aislamiento acumula resultados *Resistente* en **3 o más familias distintas** de antibióticos (contando cada familia una sola vez y sin sumar resultados *Intermedio* en esta regla del curso), se dispara una alerta epidemiológica de cepa multirresistente.
- **Tendencias:** analiza la relación entre las horas de incubación y el crecimiento bacteriano registrado.

---

## Estructura del Proyecto

```text
SIGT-LAB/
├── config.py                   # Parámetros globales de BD y umbral MDR (UMBRAL_MDR = 3)
├── conexion_db.py              # Gestión de conexiones a MySQL y MongoDB
├── esquema_mysql.sql           # Creación de BD, usuario informatica1, tablas y usuarios base
├── crud_mysql.py               # Operaciones CRUD parametrizadas y filtros combinables en MySQL
├── crud_mongo.py               # Operaciones CRUD seguras en MongoDB (3 colecciones)
├── auth.py                     # Login PBKDF2-HMAC-SHA256, bloqueo por intentos, log y roles MySQL
├── analisis.py                 # Interpretación CMI (CLSI), alertas MDR y tendencias de crecimiento
├── exportaciones.py            # Exportación JSON, resumen clínico TXT y órdenes XML HL7/FHIR
├── generador_datasets_v3.py    # Generador de datasets clínicos CLSI y casos QA
├── precarga.py                 # Carga datos de prueba en las bases de datos MySQL y MongoDB
├── validaciones.py             # Funciones de validaciones para datos
├── menus.py                    # Menus personalizados según el usuario
├── main.py                     # Flujo del programa: conección a las bases de datos, autenticación de usuario, menú
├── datos/
│   ├── usuarios_credenciales.csv
│   ├── log_accesos.txt
│   ├── puntos_corte.json
│   ├── pacientes.csv
│   ├── muestras.csv
│   ├── antibiogramas.csv
│   ├── notas_microbiologia.json
│   ├── archivos_adjuntos.json
│   └── telemetria_incubadora.json
└── pruebas/
    └── casos_invalidos_qa.csv
```

En general, el código busca cumplir 4 funciones principales

1. Autenticación y Control de Acceso: Mediante el uso de credenciales
2. Análisis Microbiológico y Alertas 
3. Consultas y Operaciones CRUD
4. Generación de reportes
