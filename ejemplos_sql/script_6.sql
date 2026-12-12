CREATE TABLE sucursales (
    id SERIAAL PRIMARY KEY,
    codigo_sucursal VARCHAR(20) UNIQUE NOT NULL,
    nombre VARCHAR(100) NOT NULL,
    ciudad VARCHAR(80) NOT NULL
);

CREATE TABLE clientes (
    id SERIAL PRIMARY KEY,
    documento VARCHAR(30) UNIQUE NOT NULL,
    nombre VARCHAR(100) NOT NULL,
    correo VARCHAR(120) UNIQUE NOT NULL
    telefono VARCHAR(30) NOT NULL
);

CREATE TABLE cuentas (
    id SERIAL PRIMARY KEY,
    numero_cuenta VARCHAR(30) UNIQUE NOT NULL,
    cliente_id INT NOT NULL REFERENCES clientes(id) ON DELETE RESTRICT,
    sucursal_id INT NOT NULL REFERENCES sucursales(cod_sucursal) ON DELETE RESTRICT,
    tipo_cuenta VARCHAR(30) DEFAULT 'AHORROS',
    saldo NUMERC(12,2) NOT NULL DEFAULT 0.00 CHECK (saldo >= 0),
    fecha_apertura TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE transacciones (
    id SERIAL PRIMARY KEY,
    cuenta_id INT NOT NULL REFERENCES cuenta(id) ON DELETE CASCADE,
    tipo VARCHAR(20) NOT NULL,
    monto NUMERIC(12,2) NOT NULL CHECK (monto > 0),
    fecha_transaccion TIMESTAMPTZ DEFAULT NOW(),
    descripcion VARCHAR(150)
);

CREATE TABLE prestamos (
    id SERIAL PRIMARY KEY,
    cliente_id INT NOT NULL REFERENCES clientes(id) ON DELETE RESTRICT,
    sucursal_id INT NOT NULL REFERENCES sucursales(id) ON DELETE RESTRICT,
    monto_solicitado NUMERIC(12,2) NOT NULL CHECK (monto_solicitado > 0),
    tasa_interes NUMERIC(5,2) NOT NULL,
    estado VARCHAR(30) DEFAULT 'ACTIVO'
);