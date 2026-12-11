-- Universidad (PostgreSQL) con ERRORES INTENCIONALES para probar la autocorrección
CREATE TABLE departamentos (
  id SERIAL PRIMARY KEY,
  nombre VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE estudiantes (
  id SERIAL PRIMARY KEY,
  nombre VARCHAR(100) NOT NULL,
  email VARCHAR(120) UNIQUE NOT NULL,
  fecha_nacimiento DATE,
  departamento_id INTEGER REFERENCES departamentos(id)
);

CREATE TABLE cursos (
  id SERIAL PRIMARY KEY,
  nombre VARCHAR(100) NOT NULL,
  creditos INT CHECK (creditos BETWEEN 1 AND 6,      -- ERROR 1: falta cerrar el paréntesis
  departamento_id INTEGER REFERENCES departamento(id) -- ERROR 2: la tabla 'departamento' no existe
);

CREATE TABLE inscripciones (                -- tabla puente N:M con atributos
  estudiante_id INTEGER NOT NULL REFERENCES estudiantes(id),
  curso_id INTEGER NOT NULL REFERENCES cursos(id),
  semestre VARCHAR(10) NOT NULL,
  nota NUMERIC(3,1) CHECK (nota >= 0 AND nota <= 5),
  PRIMARY KEY (estudiante_id, curso_id)
);

CREATE TABLE telefonos_estudiante (         -- 1:N fuerte (se embebe en MongoDB)
  id INT AUTO_INCREMENT PRIMARY KEY,        -- ERROR 3: AUTO_INCREMENT no existe en PostgreSQL
  estudiante_id INTEGER NOT NULL REFERENCES estudiantes(id),
  numero VARCHAR(20) NOT NULL,
  tipo VARCHAR(10) DEFAULT 'movil'
);
