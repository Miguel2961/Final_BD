# Persistencia Políglota con Agentes de IA (BD II)

Aplicación de escritorio en Python y Tkinter que recibe un script SQL de MySQL o PostgreSQL, detecta su dialecto, lo valida y, si hace falta, intenta corregirlo con Gemini. Después materializa el esquema, genera datos sintéticos y migra la información a MongoDB, Cassandra y Neo4j.

## Contenido

- [Características](#características)
- [Estructura del proyecto](#estructura-del-proyecto)
- [Requisitos](#requisitos)
- [Configuración e instalación](#configuración-e-instalación)
- [Ejecución](#ejecución)
- [Pruebas](#pruebas)
- [Flujo de trabajo](#flujo-de-trabajo)
- [Seguridad y comportamiento de los datos](#seguridad-y-comportamiento-de-los-datos)

## Características

- Interfaz gráfica de escritorio con Tkinter.
- Detección de dialecto SQL para MySQL y PostgreSQL.
- Validación con el motor relacional y corrección asistida por Gemini cuando se configura una API key.
- Inspección del esquema y generación de registros sintéticos respetando relaciones.
- Migración del esquema y los datos a MongoDB, Cassandra y Neo4j.
- Creación de destinos aislados por ejecución y verificación de conteos en los motores de destino.

## Estructura del proyecto

```text
.
|-- .github/
|   `-- agents/
|       `-- trabajo final.agent.md  # Configuración de agente del repositorio
|-- ejemplos_sql/
|   |-- mysql_tienda.sql            # Ejemplo de esquema MySQL
|   `-- postgres_universidad.sql    # Ejemplo de esquema PostgreSQL
|-- src/
|   |-- __init__.py
|   |-- agents/
|   |   |-- __init__.py
|   |   |-- cassandra_agent.py      # Migración a Cassandra
|   |   |-- common.py               # Funciones compartidas por los agentes
|   |   |-- detector_corrector.py   # Detección, validación y corrección SQL
|   |   |-- inspector.py            # Materialización e inspección del esquema
|   |   |-- mongo_agent.py          # Migración a MongoDB
|   |   |-- neo4j_agent.py          # Migración a Neo4j
|   |   `-- populator.py            # Generación e inserción de datos sintéticos
|   |-- controller/
|   |   |-- __init__.py
|   |   `-- orchestrator.py         # Orquestación de las fases del proceso
|   |-- db/
|   |   |-- __init__.py
|   |   |-- connections.py          # Conexiones y comprobación de motores
|   |   `-- relational.py           # Operaciones SQL y lectura del esquema
|   |-- llm/
|   |   |-- __init__.py
|   |   `-- gemini_client.py        # Cliente de la API de Gemini
|   |-- ui/
|   |   |-- __init__.py
|   |   `-- app.py                  # Interfaz gráfica
|   `-- config.py                   # Configuración desde variables de entorno
|-- tests/
|   `-- test_safety.py              # Pruebas de seguridad SQL y conexiones
|-- .env.example                    # Plantilla de configuración local
|-- .gitignore                      # Archivos excluidos de Git
|-- docker-compose.yml              # Servicios de bases de datos
|-- main.py                         # Punto de entrada
|-- requirements.txt                # Dependencias de Python
`-- README.md
```

Los archivos `.env`, entornos virtuales, cachés y resultados locales no forman parte del repositorio.

## Requisitos

- Python 3.10–3.13 con Tkinter.
- Docker y Docker Compose.
- Aproximadamente 4 GB de memoria RAM disponible para los contenedores.
- Una API key de Gemini para solicitar correcciones de scripts SQL inválidos. Es opcional si el script ya es válido.

En Python 3.12 o superior, `pyasyncore` se instala como dependencia para mantener la compatibilidad del driver de Cassandra.

## Configuración e instalación

Clona el repositorio y entra en su directorio. Luego crea y activa un entorno virtual:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

En Linux o macOS, activa el entorno con:

```bash
source .venv/bin/activate
```

Instala las dependencias y crea tu archivo de configuración local:

```bash
python -m pip install -r requirements.txt
```

En PowerShell:

```powershell
Copy-Item .env.example .env
```

En Linux o macOS:

```bash
cp .env.example .env
```

Edita `.env` y sustituye los valores de ejemplo por contraseñas distintas y seguras. Configura `GEMINI_API_KEY` si necesitas correcciones con Gemini; puedes dejarla vacía si solo ejecutarás scripts válidos.

## Ejecución

Desde la raíz del proyecto, inicia los servicios:

```bash
docker compose up -d
docker compose ps
```

Espera a que PostgreSQL, MySQL, MongoDB, Cassandra y Neo4j indiquen que están saludables. El servicio auxiliar `cassandra-init` configura la contraseña de Cassandra y finaliza cuando termina.

Inicia la aplicación:

```bash
python main.py
```

En la interfaz:

1. Carga un archivo `.sql` de `ejemplos_sql/` o uno propio.
2. Selecciona la cantidad de registros sintéticos por tabla (de 1 a 50).
3. Ejecuta el flujo y consulta el progreso y los resultados en las pestañas.

Los puertos y credenciales de conexión se configuran mediante `.env`; revisa los valores de `.env.example`.

## Pruebas

Ejecuta las pruebas automatizadas desde la raíz:

```bash
python -m unittest discover -s tests -v
```

## Flujo de trabajo

El controlador coordina estas fases:

1. **Detección y corrección SQL:** identifica MySQL o PostgreSQL y valida el script; Gemini puede proponer correcciones si está configurado.
2. **Materialización e inspección:** crea el esquema relacional e inspecciona tablas, columnas y relaciones.
3. **Poblado sintético:** genera los registros solicitados y respeta las relaciones entre tablas cuando es posible.
4. **Migración a MongoDB:** genera colecciones y decide cuándo embeber documentos o mantener referencias.
5. **Migración a Cassandra:** crea tablas orientadas a consultas y desnormaliza los datos necesarios.
6. **Migración a Neo4j:** transforma tablas y llaves foráneas en nodos y relaciones.

Antes de ejecutar el proceso se comprueba la conexión con los cinco motores. Los resultados incluyen conteos verificados y se muestran en la interfaz.

## Seguridad y comportamiento de los datos

- **No subas `.env` a Git.** Contiene credenciales y está excluido por `.gitignore`. Sube únicamente `.env.example`, que sirve como plantilla y no debe contener secretos reales.
- Los scripts SQL deben contener `CREATE TABLE`, `CREATE [UNIQUE] INDEX` y `ALTER TABLE`; los procedimientos, funciones y triggers no se admiten. Las sentencias de inserción se omiten porque los datos los genera la aplicación. Las operaciones destructivas y los objetos cualificados se rechazan.
- Cada ejecución crea una base relacional nueva y destinos aislados en MongoDB y Cassandra. En Neo4j, los nodos y relaciones quedan identificados por ejecución.
- Los datos y volúmenes de ejecuciones anteriores se conservan; detener los contenedores no elimina los volúmenes.
