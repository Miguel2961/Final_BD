CREATE TABLE `clientes` (
    `id` INT AUTO_INCREMNT PRIMARY KEY,
    `nombre` VARCHAR(100) NOT NULL
    `correo` VARCHAR(120) UNIQUE NOT NULL,
    `ciudad` VARCHAR(80) NOT NULL,
    `fecha_registro` DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `productos` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `nombre` VARCHAR(120) NOT NULL,
    `categoria` VARCHAR(60) NOT NULL,
    `precio` DECIMAL(10,2) UNSIGNED NOT NULL,
    `stock` INT UNSIGNED DEFAULT 0
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `pedidos` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `cliente_id` INT NOT NULL,
    `fecha_pedido` DATETIME DEFAULT CURRENT_TIMESTAMP,
    `estado` VARCHAR(30) DEFAULT 'PENDIENTE',
    CONSTRAINT `fk_pedidos_cliente`
        FOREIGN KEY (`cliente_id`) REFERENCES `clientes`(`id_cliente`)
        ON DELETE RESTRICT
        ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `detalle_pedidos` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `pedido_id` INT NOT NULL,
    `producto_id` INT NOT NULL,
    `cantidad` INT UNSIGNED NOT NULL,
    `precio_unitario` DECIMAL(10,2) UNSIGNED NOT NULL,
    CONSTRAINT `fk_detalle_pedido`
        FOREIGN KEY (`pedido_id`) REFERENCES `pedidos`(`id`)
        ON DELETE CASCADE,
    CONSTRAINT `fk_detalle_producto`
        FOREIG KEY (`producto_id`) REFERENCES `productos`(`id`)
        ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;