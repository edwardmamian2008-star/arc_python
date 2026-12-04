# ============================================================================
# calidad_dir_general/carga_programas.py  ->  FORMATO Y CARGA MASIVA DE PROGRAMAS
# Solo lo usa el rol de Aseguramiento dirección general.
#
#   1) crear_formato()    genera el Excel plantilla (con los catálogos de la base)
#   2) cargar_programas() lee el Excel lleno, lo VALIDA, muestra un informe y,
#                         si no hay errores y se confirma, lo guarda TODO junto.
#
# La carga solo AGREGA y ACTUALIZA programas (nunca borra): a los programas se
# cuelgan registros y autoevaluaciones, y borrarlos rompería ese historial.
# Un programa se identifica por (código del programa + código del centro).
# ============================================================================
import os
import datetime
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.worksheet.datavalidation import DataValidation
import config.conexion as conexion
from utils import ui

connect = conexion.conectar()
database = connect[0]
cursor = connect[1]

NOMBRE_FORMATO = "formato_programas.xlsx"
MODALIDADES = ["presencial", "virtual", "a_distancia"]
MAX_FILAS = 1000   # filas con lista desplegable en la plantilla

# (encabezado, obligatorio, explicación)
COLUMNAS = [
    ("codigo_centro",    True,  "Código del centro de formación (ej: 9113). Elegir de la lista."),
    ("codigo_programa",  True,  "Código del programa (ej: 228118). Máximo 30 caracteres."),
    ("nombre_programa",  True,  "Nombre completo del programa. Máximo 300 caracteres."),
    ("area",             True,  "Área de formación. Elegir de la lista."),
    ("nivel_formacion",  True,  "Nivel de formación (ej: Tecnólogo). Elegir de la lista."),
    ("codigo_snies",     False, "Opcional. Código SNIES del programa. Si se deja vacío en un programa que ya existe, se conserva el que tenía."),
    ("modalidad",        False, "Opcional. presencial, virtual o a_distancia. Si se deja vacío en un programa que ya existe, se conserva la que tenía."),
]


# ---------------------------------------------------------------------------
# Catálogos (se leen de la base para que la plantilla siempre esté al día)
# ---------------------------------------------------------------------------
def _catalogos():
    cursor.execute(
        """SELECT c.codigo_centro_formacion, c.nombre_centro_formacion, r.nombre_regional
           FROM centro_formacion c
           INNER JOIN regional r ON c.id_regionalFK = r.id_regional
           ORDER BY c.codigo_centro_formacion"""
    )
    centros = cursor.fetchall()
    cursor.execute("SELECT nombre_area FROM area ORDER BY nombre_area")
    areas = [r[0] for r in cursor.fetchall()]
    cursor.execute("SELECT nombre_nivel_formacion FROM nivel_formacion ORDER BY nombre_nivel_formacion")
    niveles = [r[0] for r in cursor.fetchall()]
    return centros, areas, niveles


# ---------------------------------------------------------------------------
# 1) CREAR FORMATO
# ---------------------------------------------------------------------------
def crear_formato():
    centros, areas, niveles = _catalogos()
    libro = openpyxl.Workbook()

    # --- Hoja Programas (donde se llena) ---
    hoja = libro.active
    hoja.title = "Programas"
    for n, (nombre, obligatorio, _) in enumerate(COLUMNAS, start=1):
        celda = hoja.cell(row=1, column=n, value=nombre)
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor="1F4E78" if obligatorio else "7F7F7F")
        celda.alignment = Alignment(horizontal="center")
        hoja.column_dimensions[celda.column_letter].width = 22 if n != 3 else 55
    hoja.freeze_panes = "A2"

    # --- Hoja Catálogos (de donde salen las listas desplegables) ---
    cat = libro.create_sheet("Catalogos")
    encabezados = {1: "codigo_centro", 2: "nombre_centro", 3: "regional",
                   5: "area", 7: "nivel_formacion", 9: "modalidad"}
    for col, texto in encabezados.items():
        cat.cell(row=1, column=col, value=texto).font = Font(bold=True)
    for i, (codigo, nombre, regional) in enumerate(centros, start=2):
        cat.cell(row=i, column=1, value=codigo)
        cat.cell(row=i, column=2, value=nombre)
        cat.cell(row=i, column=3, value=regional)
    for i, a in enumerate(areas, start=2):
        cat.cell(row=i, column=5, value=a)
    for i, n in enumerate(niveles, start=2):
        cat.cell(row=i, column=7, value=n)
    for i, m in enumerate(MODALIDADES, start=2):
        cat.cell(row=i, column=9, value=m)
    for letra, ancho in (("A", 15), ("B", 60), ("C", 30), ("E", 40), ("G", 22), ("I", 15)):
        cat.column_dimensions[letra].width = ancho

    # --- Listas desplegables (para que no se escriba mal) ---
    def lista(rango, columna_programas):
        dv = DataValidation(type="list", formula1=rango, allow_blank=True,
                            showErrorMessage=True,
                            errorTitle="Valor no válido",
                            error="Elige un valor de la lista (hoja Catalogos).")
        hoja.add_data_validation(dv)
        dv.add(f"{columna_programas}2:{columna_programas}{MAX_FILAS + 1}")
    lista(f"=Catalogos!$A$2:$A${len(centros) + 1}", "A")
    lista(f"=Catalogos!$E$2:$E${max(len(areas), 1) + 1}", "D")
    lista(f"=Catalogos!$G$2:$G${max(len(niveles), 1) + 1}", "E")
    lista(f"=Catalogos!$I$2:$I${len(MODALIDADES) + 1}", "G")

    # --- Hoja Instrucciones ---
    ins = libro.create_sheet("Instrucciones")
    ins.column_dimensions["A"].width = 22
    ins.column_dimensions["B"].width = 14
    ins.column_dimensions["C"].width = 95
    ins["A1"] = "CÓMO LLENAR EL FORMATO"
    ins["A1"].font = Font(bold=True, size=14)
    textos = [
        "1. Llena la hoja 'Programas' desde la fila 2 (una fila por programa). No cambies los encabezados.",
        "2. Las columnas con encabezado azul son obligatorias; las grises son opcionales.",
        "3. Un programa se identifica por codigo_programa + codigo_centro: el mismo código puede existir en varios centros.",
        "4. Si el programa ya existe, la carga lo ACTUALIZA; si no existe, lo CREA. La carga nunca borra programas.",
        "5. Si hay algún error, no se guarda nada: el sistema muestra la fila y el motivo para corregirlo.",
    ]
    for i, t in enumerate(textos, start=3):
        ins.cell(row=i, column=1, value=t)
    fila = len(textos) + 4
    for col, titulo in enumerate(("Columna", "Obligatoria", "Qué va"), start=1):
        ins.cell(row=fila, column=col, value=titulo).font = Font(bold=True)
    for i, (nombre, obligatorio, explicacion) in enumerate(COLUMNAS, start=fila + 1):
        ins.cell(row=i, column=1, value=nombre)
        ins.cell(row=i, column=2, value="Sí" if obligatorio else "No")
        ins.cell(row=i, column=3, value=explicacion)

    ruta = os.path.abspath(NOMBRE_FORMATO)
    try:
        libro.save(ruta)
    except PermissionError:
        print(f"\n❌ No se pudo guardar: cierra el archivo '{NOMBRE_FORMATO}' si lo tienes abierto en Excel.")
        return
    print(f"\n✅ Formato creado: {ruta}")
    print(f"   Trae {len(centros)} centros, {len(areas)} áreas y {len(niveles)} niveles de la base de datos.")
    ui.pausa()


# ---------------------------------------------------------------------------
# 2) CARGAR PROGRAMAS
# ---------------------------------------------------------------------------
def _texto(valor):
    # Convierte una celda a texto limpio. Excel guarda 9113 como número (9113.0):
    # aquí se deja "9113", sin ".0".
    if valor is None:
        return ""
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    return str(valor).strip()


def _leer_excel(ruta):
    # Devuelve (filas, error). Cada fila es (número_de_fila_en_excel, [7 valores]).
    try:
        libro = openpyxl.load_workbook(ruta, data_only=True, read_only=True)
    except Exception as e:
        return None, f"No se pudo abrir el archivo: {e}"
    if "Programas" not in libro.sheetnames:
        return None, "El archivo no tiene la hoja 'Programas'. Usa el formato que genera el sistema."

    filas = []
    esperados = [c[0] for c in COLUMNAS]
    for n, fila in enumerate(libro["Programas"].iter_rows(values_only=True), start=1):
        fila = list(fila) + [None] * len(esperados)
        fila = fila[:len(esperados)]
        if n == 1:
            encabezados = [_texto(x).lower() for x in fila]
            if encabezados != esperados:
                return None, ("Los encabezados no coinciden con el formato. "
                              f"Deben ser, en orden: {', '.join(esperados)}")
            continue
        if all(_texto(x) == "" for x in fila):
            continue   # fila vacía: se ignora
        filas.append((n, [_texto(x) for x in fila]))
    return filas, None


def cargar_programas(usuario):
    ruta = input("\nRuta del archivo Excel (puedes arrastrarlo aquí): ").strip().strip('"').strip("'")
    if not ruta or not os.path.isfile(ruta):
        print("❌ No se encontró ese archivo.")
        return

    filas, error = _leer_excel(ruta)
    if error:
        print("❌", error)
        return
    if not filas:
        print("El archivo no tiene programas para cargar (la hoja está vacía).")
        return

    # --- Catálogos para validar (todo en minúsculas para comparar sin importar mayúsculas) ---
    cursor.execute("SELECT codigo_centro_formacion, id_centro_formacion FROM centro_formacion")
    centros = {str(c[0]).strip(): c[1] for c in cursor.fetchall()}
    cursor.execute("SELECT nombre_area, id_area FROM area")
    areas = {str(a[0]).strip().lower(): a[1] for a in cursor.fetchall()}
    cursor.execute("SELECT nombre_nivel_formacion, id_nivel_formacion FROM nivel_formacion")
    niveles = {str(n[0]).strip().lower(): n[1] for n in cursor.fetchall()}
    # Programas que ya existen: (código programa, id centro) -> id
    cursor.execute("SELECT codigo_programa, id_centro_formacionFK, id_programa FROM programa")
    existentes = {(str(p[0]).strip(), p[1]): p[2] for p in cursor.fetchall()}

    # --- Validación fila por fila ---
    errores, nuevos, actualizar, vistos = [], [], [], set()
    for n, (cod_centro, cod_prog, nombre, area, nivel, snies, modalidad) in filas:
        problemas = []
        id_centro = centros.get(cod_centro)
        if not cod_centro:
            problemas.append("falta codigo_centro")
        elif id_centro is None:
            problemas.append(f"el centro '{cod_centro}' no existe")
        if not cod_prog:
            problemas.append("falta codigo_programa")
        elif len(cod_prog) > 30:
            problemas.append("codigo_programa pasa de 30 caracteres")
        if not nombre:
            problemas.append("falta nombre_programa")
        elif len(nombre) > 300:
            problemas.append("nombre_programa pasa de 300 caracteres")
        id_area = areas.get(area.lower())
        if not area:
            problemas.append("falta area")
        elif id_area is None:
            problemas.append(f"el área '{area}' no existe")
        id_nivel = niveles.get(nivel.lower())
        if not nivel:
            problemas.append("falta nivel_formacion")
        elif id_nivel is None:
            problemas.append(f"el nivel '{nivel}' no existe")
        if snies and len(snies) > 20:
            problemas.append("codigo_snies pasa de 20 caracteres")
        mod = modalidad.lower().replace(" ", "_") if modalidad else None
        if mod and mod not in MODALIDADES:
            problemas.append(f"modalidad '{modalidad}' no válida (usa: {', '.join(MODALIDADES)})")

        if not problemas and cod_prog and id_centro is not None:
            if (cod_prog, id_centro) in vistos:
                problemas.append("programa repetido en el archivo (mismo código y centro)")
            vistos.add((cod_prog, id_centro))

        if problemas:
            errores.append((n, "; ".join(problemas)))
            continue
        dato = (id_centro, id_area, id_nivel, cod_prog, nombre, snies or None, mod)
        id_existente = existentes.get((cod_prog, id_centro))
        if id_existente:
            actualizar.append(dato + (id_existente,))
        else:
            nuevos.append(dato)

    # --- Informe ---
    print("\n===== INFORME DE LA CARGA =====")
    print(f"  Filas leídas:                {len(filas)}")
    print(f"  Programas nuevos:            {len(nuevos)}")
    print(f"  Programas que se actualizan: {len(actualizar)}")
    print(f"  Filas con error:             {len(errores)}")
    if errores:
        print("\n  Errores (corrígelos y vuelve a subir el archivo):")
        for n, motivo in errores[:20]:
            print(f"    Fila {n}: {motivo}")
        if len(errores) > 20:
            print(f"    ... y {len(errores) - 20} más")
        print("\nNo se guardó nada.")
        ui.pausa()
        return

    if input("\nEscribe SI para guardar estos cambios: ").strip().lower() != "si":
        print("Carga cancelada. No se guardó nada.")
        return

    # --- Guardar TODO en una sola operación (o todo o nada) ---
    try:
        ui.barra_carga("Guardando programas")
        if nuevos:
            cursor.executemany(
                """INSERT INTO programa
                   (id_centro_formacionFK, id_areaFK, id_nivel_formacionFK,
                    codigo_programa, nombre_programa, codigo_snies, modalidad)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                nuevos
            )
        if actualizar:
            # COALESCE: si snies/modalidad vienen vacíos, se conserva lo que ya tenía
            cursor.executemany(
                """UPDATE programa
                   SET id_areaFK = %s, id_nivel_formacionFK = %s, nombre_programa = %s,
                       codigo_snies = COALESCE(%s, codigo_snies),
                       modalidad = COALESCE(%s, modalidad)
                   WHERE id_programa = %s""",
                [(d[1], d[2], d[4], d[5], d[6], d[7]) for d in actualizar]
            )
        # Historial de la carga: quién, cuándo y cuántos
        cursor.execute(
            """INSERT INTO carga_programa
               (id_usuarioFK, nombre_archivo, programas_nuevos, programas_actualizados)
               VALUES (%s, %s, %s, %s)""",
            (usuario["id"], os.path.basename(ruta), len(nuevos), len(actualizar))
        )
        database.commit()
        print(f"\n✅ Carga terminada: {len(nuevos)} nuevos y {len(actualizar)} actualizados.")
    except Exception as e:
        database.rollback()
        print("❌ Error al guardar (no se guardó nada):", e)
        print("   Si dice que la tabla carga_programa no existe, corre migracion_paso7_carga_programas.sql")
    ui.pausa()