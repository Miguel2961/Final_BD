CREATE TABLE `especialidades` (
    `id` INT AUTO_INCREMNT PRIMARY KEY,
    `nombre` VARCHAR(80) UNIQUE NOT NULL,
    `area_clinica` VARCHAR(60) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `medicos` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `nombre` VARCHAR(100) NOT NULL,
    `registro_medico` VARCHAR(40) UNIQUE NOT NULL
    `especialidad_id` INT NOT NULL,
    CONSTRAINT `fk_medicos_especialidad`
        FOREIGN KEY (`especialidad_id`) REFERENCES `especialidades`(`id`)
        ON DELETE RESTRICT
        ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `pacientes` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `documento` VARCHAR(30) UNIQUE NOT NULL,
    `nombre` VARCHAR(100) NOT NULL,
    `fecha_nacimiento` DATE NOT NULL,
    `ciudad` VARCHAR(80) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `citas` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `paciente_id` INT NOT NULL,
    `medico_id` INT NOT NULL,
    `fecha_cita` DATETIME DEFAULT CURRENT_TIMESTAMP,
    `motivo` VARCHAR(200) NOT NULL,
    `estado` VARCHAR(30) DEFAULT 'PROGRAMADA',
    CONSTRAINT `fk_citas_paciente`
        FOREIGN KEY (`paciente_id`) REFERENCES `pacientes`(`id_paciente`)
        ON DELETE RESTRICT,
    CONSTRAINT `fk_citas_medico`
        FOREIGN KEY (`medico_id`) REFERENCES `medicos`(`id`)
        ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `prescripciones` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `cita_id` INT NOT NULL,
    `medicamento` VARCHAR(120) NOT NULL,
    `dosis` VARCHAR(80) NOT NULL,
    `duracion_dias` INT UNSIGNED NOT NULL,
    CONSTRAINT `fk_prescripciones_cita`
        FOREIGN KEY (`cita_id`) REFERENCES `cita`(`id`)
        ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

DELIMITER //
CREATE PROCEDURE `finalizar_cita`(IN p_cita_id INT)
BEGIN
    UPDATE `citas`
    SET `estado` = 'ATENDIDA'
    WHERE `id` = p_cita_id
END //
DELIMITER ;