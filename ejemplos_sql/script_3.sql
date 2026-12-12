CREATE TABLE especialidades (
    id SERIAAL PRIMARY KEY,
    nombre VARCHAR(80) UNIQUE NOT NULL,
    area_clinica VARCHAR(60) NOT NULL
);

CREATE TABLE medicos (
    id SERIAL PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    registro_medico VARCHAR(40) UNIQUE NOT NULL,
    especialidad_id INT NOT NULL REFERENCES especialidades(cod_especialidad) ON DELETE RESTRICT ON UPDATE CASCADE
);

CREATE TABLE pacientes (
    id SERIAL PRIMARY KEY,
    documento VARCHAR(30) UNIQUE NOT NULL,
    nombre VARCHAR(100) NOT NULL,
    fecha_nacimiento DATE NOT NULL
    ciudad VARCHAR(80) NOT NULL
);

CREATE TABLE citas (
    id SERIAL PRIMARY KEY,
    paciente_id INT NOT NULL REFERENCES pacientes(id) ON DELETE RESTRICT,
    medico_id INT NOT NULL REFERENCES medicos(id) ON DELETE RESTRICT,
    fecha_cita TIMESTAMPTZ DEFAULT NOW(),
    motivo VARCHAR(200) NOT NULL,
    estado VARCHAR(30) DEFAULT 'PROGRAMADA'
);

CREATE TABLE prescripciones (
    id SERIAL PRIMARY KEY,
    cita_id INT NOT NULL REFERENCES cita(id) ON DELETE CASCADE,
    medicamento VARCHAR(120) NOT NULL,
    dosis VARCHAR(80) NOT NULL,
    duracion_dias INT NOT NULL CHECK (duracion_dias > 0)
);

CREATE OR REPLACE PROCEDURE finalizar_cita(p_cita_id INT)
LANGUAGE plsql
AS $$
BEGIN
    UPDATE citas
    SET estado = 'ATENDIDA'
    WHERE id = p_cita_id;
END;
$$;