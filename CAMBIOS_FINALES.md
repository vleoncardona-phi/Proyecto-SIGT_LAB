# SIGT-LAB - Notas finales

Autores: Julián, Ana, Valeria, Emmanuel

## Poner en marcha (en este orden)

1. Instalar drivers:        `pip install mysql-connector-python pymongo`
2. Si la base ya existía:   `DROP DATABASE ProF_Info120262;`   (para aplicar los cambios de las tablas)
3. Crear base, usuario y tablas, COMO ROOT:   `mysql -u root -p < esquema_mysql.sql`
   (el script crea el usuario informatica1, por eso necesita root)
4. Cargar datos de prueba:  `python precarga.py`
5. Ejecutar:                `python main.py`
   Accesos de prueba: admin_lab / Admin2026*   |   bact_laura / Micro2026!

## Correcciones sobre la versión anterior del equipo

- esquema_mysql.sql: `UNIQUE (id_muestra, antibiotico)` en antibiogramas. Un antibiótico no se repite en una muestra.
- menus.py: avisa "No hay conexión con MySQL" cuando el servidor está apagado (antes decía que el paciente o la
  muestra no existían), y avisa si el antibiótico ya está registrado en la muestra.
- crud_mysql.py: nueva función `hay_conexion_mysql()`.

## Nota sobre generador_datasets_v3.py

Por defecto reescribe datos/puntos_corte.json con la tabla híbrida (bloques por microorganismo + respaldo plano).
Si Rol 2 modifica ese archivo a mano, ejecutar el generador lo sobrescribe.

## Dumps para la entrega (Windows, desde la carpeta del proyecto)

    mkdir sql
    mkdir mongo
    mysqldump -u informatica1 -p --routines --result-file=sql\ProF_Info120262.sql ProF_Info120262
    mongodump --host localhost --port 27017 --db ProF_Info120262 --out mongo
