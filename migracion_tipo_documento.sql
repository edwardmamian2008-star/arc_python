USE proyecto_arc;

CREATE TABLE IF NOT EXISTS tipo_documento (
  id_tipo_documento INT NOT NULL AUTO_INCREMENT,
  codigo VARCHAR(10) NOT NULL,
  nombre VARCHAR(100) NOT NULL,
  PRIMARY KEY (id_tipo_documento),
  UNIQUE KEY uq_tipo_documento_codigo (codigo)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT INTO tipo_documento (id_tipo_documento, codigo, nombre) VALUES
  (1, 'CC',  'Cédula de Ciudadanía'),
  (2, 'TI',  'Tarjeta de Identidad'),
  (3, 'CE',  'Cédula de Extranjería'),
  (4, 'PA',  'Pasaporte'),
  (5, 'PPT', 'Permiso por Protección Temporal'),
  (6, 'PEP', 'Permiso Especial de Permanencia'),
  (7, 'RC',  'Registro Civil de Nacimiento'),
  (8, 'NIT', 'Número de Identificación Tributaria')
ON DUPLICATE KEY UPDATE nombre = VALUES(nombre);

-- Si las columnas ya existen, comenta este bloque
ALTER TABLE usuario
  ADD COLUMN id_tipo_documentoFK INT NULL AFTER apellidos_usuario,
  ADD COLUMN numero_documento VARCHAR(30) NULL AFTER id_tipo_documentoFK,
  ADD KEY idx_usuario_tipo_documento (id_tipo_documentoFK),
  ADD CONSTRAINT fk_usuario_tipo_documento
    FOREIGN KEY (id_tipo_documentoFK)
    REFERENCES tipo_documento (id_tipo_documento)
    ON UPDATE CASCADE;
