CREATE TABLE `sucursales` (
    `id` INT AUTO_INCREMNT PRIMARY KEY,
    `codigo_sucursal` VARCHAR(20) UNIQUE NOT NULL,
    `nombre` VARCHAR(100) NOT NULL,
    `ciudad` VARCHAR(80) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `clientes` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `documento` VARCHAR(30) UNIQUE NOT NULL,
    `nombre` VARCHAR(100) NOT NULL,
    `correo` VARCHAR(120) UNIQUE NOT NULL
    `telefono` VARCHAR(30) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `cuentas` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `numero_cuenta` VARCHAR(30) UNIQUE NOT NULL,
    `cliente_id` INT NOT NULL,
    `sucursal_id` INT NOT NULL,
    `tipo_cuenta` VARCHAR(30) DEFAULT 'AHORROS',
    `saldo` DECMAL(12,2) UNSIGNED NOT NULL DEFAULT 0.00,
    `fecha_apertura` DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT `fk_cuentas_cliente`
        FOREIGN KEY (`cliente_id`) REFERENCES `clientes`(`id_cliente`)
        ON DELETE RESTRICT,
    CONSTRAINT `fk_cuentas_sucursal`
        FOREIGN KEY (`sucursal_id`) REFERENCES `sucursales`(`id`)
        ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `transacciones` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `cuenta_id` INT NOT NULL,
    `tipo` VARCHAR(20) NOT NULL,
    `monto` DECIMAL(12,2) UNSIGNED NOT NULL,
    `fecha_transaccion` DATETIME DEFAULT CURRENT_TIMESTAMP,
    `descripcion` VARCHAR(150),
    CONSTRAINT `fk_transacciones_cuenta`
        FOREIGN KEY (`cuenta_id`) REFERENCES `cuenta`(`id`)
        ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `prestamos` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `cliente_id` INT NOT NULL,
    `sucursal_id` INT NOT NULL,
    `monto_solicitado` DECIMAL(12,2) UNSIGNED NOT NULL,
    `tasa_interes` DECIMAL(5,2) NOT NULL,
    `estado` VARCHAR(30) DEFAULT 'ACTIVO',
    CONSTRAINT `fk_prestamos_cliente`
        FOREIGN KEY (`cliente_id`) REFERENCES `clientes`(`id`)
        ON DELETE RESTRICT,
    CONSTRAINT `fk_prestamos_sucursal`
        FOREIGN KEY (`sucursal_id`) REFERENCES `sucursales`(`id`)
        ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;