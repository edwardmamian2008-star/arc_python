# ============================================================================
# calidad_dir_general/calidad_general.py  ->  ASEGURAMIENTO DIRECCIÓN GENERAL
# Rol nacional: SOLO CONSULTA. Ve los programas de todo el país y, desde cada
# programa, sus registros calificados y autoevaluaciones. No crea registros ni
# autoevaluaciones (eso lo hace Calidad de cada centro).
# Todo parte del PROGRAMA:  regional -> centro -> programa -> registro -> autoevaluación
# ============================================================================
import math
import config.conexion as conexion
from utils import ui
from catalogos import listas
import calidad.registros as registros
import calidad_dir_general.carga_programas as carga  # <-- IMPORTAMOS LA CARGA

connect = conexion.conectar()
database = connect[0]
cursor = connect[1]

# Cuántos programas se muestran por página
POR_PAGINA = 10

# Unión que se repite: programa -> centro -> regional
_FROM_PROGRAMAS = """FROM programa p
    INNER JOIN centro_formacion c ON p.id_centro_formacionFK = c.id_centro_formacion
    INNER JOIN regional r ON c.id_regionalFK = r.id_regional"""


def menu(usuario):
    # "usuario" es el diccionario del login (no se necesita filtrar por centro:
    # este rol ve todo el país)
    while True:
        print("""
===== MENÚ ASEGURAMIENTO DIRECCIÓN GENERAL =====
  1 - Listar programas de formación (a nivel nacional)
  2 - Alertas nacionales de renovación
  3 - Crear formato Excel para subir programas
  4 - Cargar programas desde Excel
  5 - Salir
""")
        opcion = input("Elige una opción: ").strip()

        if opcion == "1":
            listar_programas_nacionales()
        elif opcion == "2":
            alertas_nacionales()
        elif opcion == "3":
            carga.crear_formato()
        elif opcion == "4":
            carga.cargar_programas(usuario)
        elif opcion == "5":
            print("Hasta pronto")
            break
        else:
            print("Opción no válida")


def _armar_filtros(f):
    # Arma el WHERE y sus parámetros según los filtros activos (f es un diccionario)
    condiciones, params = [], []
    if f["id_regional"]:
        condiciones.append("r.id_regional = %s")
        params.append(f["id_regional"])
    if f["id_centro"]:
        condiciones.append("c.id_centro_formacion = %s")
        params.append(f["id_centro"])
    if f["texto"]:
        # Busca por INICIO de palabra en el nombre, o por inicio del código.
        # Se escapan % y _ para que el usuario no los use como comodines.
        t = f["texto"].replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        condiciones.append(
            "(p.nombre_programa LIKE %s OR p.nombre_programa LIKE %s OR p.codigo_programa LIKE %s)"
        )
        params += [t + "%", "% " + t + "%", t + "%"]
    donde = (" WHERE " + " AND ".join(condiciones)) if condiciones else ""
    return donde, params


def _elegir_regional(f):
    # Elige una regional para filtrar (y borra el centro, que pertenecía a otra)
    opciones = listas.listar_regionales()
    id_regional = ui.elegir_opcion("Regionales", opciones)
    if id_regional is None:
        return
    f["id_regional"] = id_regional
    f["nombre_regional"] = dict(opciones)[id_regional]
    f["id_centro"], f["nombre_centro"] = None, None


def _elegir_centro(f):
    # Los centros se eligen DENTRO de una regional; si no hay, se pide primero
    if not f["id_regional"]:
        print("Primero elige la regional.")
        _elegir_regional(f)
        if not f["id_regional"]:
            return
    opciones = listas.listar_centros_por_regional(f["id_regional"])
    id_centro = ui.elegir_opcion(f"Centros de {f['nombre_regional']}", opciones)
    if id_centro is None:
        return
    f["id_centro"] = id_centro
    f["nombre_centro"] = dict(opciones)[id_centro]


def listar_programas_nacionales():
    # Lista paginada de TODOS los programas del país, con buscador y filtros
    f = {"id_regional": None, "nombre_regional": None,
         "id_centro": None, "nombre_centro": None, "texto": ""}
    pagina = 1

    while True:
        donde, params = _armar_filtros(f)

        cursor.execute(f"SELECT COUNT(*) {_FROM_PROGRAMAS}{donde}", params)
        total = cursor.fetchone()[0]
        paginas = max(1, math.ceil(total / POR_PAGINA))
        pagina = min(max(pagina, 1), paginas)

        # El estado del programa es el de su registro MÁS RECIENTE (si tiene)
        cursor.execute(
            f"""SELECT p.id_programa, p.codigo_programa, p.nombre_programa,
                       c.codigo_centro_formacion, c.nombre_centro_formacion, r.nombre_regional,
                       (SELECT v.estado_registro FROM v_registro_estado v
                        WHERE v.id_programaFK = p.id_programa
                        ORDER BY v.fecha_inicio DESC LIMIT 1)
                {_FROM_PROGRAMAS}{donde}
                ORDER BY p.nombre_programa, c.nombre_centro_formacion
                LIMIT %s OFFSET %s""",
            params + [POR_PAGINA, (pagina - 1) * POR_PAGINA]
        )
        filas = cursor.fetchall()

        print("\n===== PROGRAMAS A NIVEL NACIONAL =====")
        print(f"Regional: {f['nombre_regional'] or 'Todas'} | "
              f"Centro: {f['nombre_centro'] or 'Todos'} | "
              f"Búsqueda: {f['texto'] or '(ninguna)'}")
        print(f"Página {pagina}/{paginas}  ({total} programas)\n")
        if not filas:
            print("  (No hay programas con esos filtros)")
        for n, fila in enumerate(filas, start=1):
            # fila: 0=id 1=código 2=nombre 3=cód. centro 4=centro 5=regional 6=estado
            print(f"  {n}. [{fila[1]}] {fila[2]}")
            print(f"       Centro: [{fila[3]}] {fila[4]} | Regional: {fila[5]} | "
                  f"Registro: {fila[6] or 'sin registro'}")

        print("\n  Número = ver detalle | n = siguiente | p = anterior | b = buscar")
        print("  r = filtrar regional | c = filtrar centro | l = limpiar filtros | s = salir")
        orden = input("Elige: ").strip().lower()

        if orden == "s":
            return
        elif orden == "n":
            pagina += 1
        elif orden == "p":
            pagina -= 1
        elif orden == "b":
            f["texto"] = input("Buscar por nombre o código (vacío para quitar): ").strip()
            pagina = 1
        elif orden == "r":
            _elegir_regional(f)
            pagina = 1
        elif orden == "c":
            _elegir_centro(f)
            pagina = 1
        elif orden == "l":
            f.update({"id_regional": None, "nombre_regional": None,
                      "id_centro": None, "nombre_centro": None, "texto": ""})
            pagina = 1
        elif orden.isdigit() and 1 <= int(orden) <= len(filas):
            detalle_programa(filas[int(orden) - 1][0])
        else:
            print("Opción no válida")


def detalle_programa(id_programa):
    # Datos del programa + sus registros calificados y autoevaluaciones
    cursor.execute(
        """SELECT p.codigo_programa, p.nombre_programa, n.nombre_nivel_formacion,
                  a.nombre_area, c.codigo_centro_formacion, c.nombre_centro_formacion,
                  r.nombre_regional, m.nombre_municipio
           FROM programa p
           INNER JOIN nivel_formacion n ON p.id_nivel_formacionFK = n.id_nivel_formacion
           INNER JOIN area a ON p.id_areaFK = a.id_area
           INNER JOIN centro_formacion c ON p.id_centro_formacionFK = c.id_centro_formacion
           INNER JOIN regional r ON c.id_regionalFK = r.id_regional
           INNER JOIN municipio m ON c.id_municipioFK = m.id_municipio
           WHERE p.id_programa = %s""",
        (id_programa,)
    )
    p = cursor.fetchone()
    if not p:
        print("Programa no encontrado.")
        return

    print(f"\n===== [{p[0]}] {p[1]} =====")
    print(f"  Nivel: {p[2]} | Área: {p[3]}")
    print(f"  Centro: [{p[4]}] {p[5]} ({p[7]})")
    print(f"  Regional: {p[6]}")
    # Se reutiliza la misma función que usa Calidad de centro
    registros.mostrar_registros_programa(id_programa)
    ui.pausa()


def alertas_nacionales():
    # Registros de TODO el país que ya están "por renovar" o "vencidos", por regional
    cursor.execute(
        """SELECT r.nombre_regional, c.codigo_centro_formacion, c.nombre_centro_formacion,
                  p.nombre_programa, v.codigo_registro, v.fecha_fin,
                  v.dias_para_vencer, v.estado_registro
           FROM v_registro_estado v
           INNER JOIN programa p ON v.id_programaFK = p.id_programa
           INNER JOIN centro_formacion c ON p.id_centro_formacionFK = c.id_centro_formacion
           INNER JOIN regional r ON c.id_regionalFK = r.id_regional
           WHERE v.estado_registro IN ('por_renovar', 'vencido')
           ORDER BY r.nombre_regional, v.fecha_fin"""
    )
    filas = cursor.fetchall()
    if not filas:
        print("\nNo hay registros por renovar ni vencidos en el país.")
        ui.pausa()
        return

    print("\n⚠️  ALERTAS NACIONALES DE RENOVACIÓN")
    regional_actual = None
    for f in filas:
        # f: 0=regional 1=cód. centro 2=centro 3=programa 4=código registro
        #    5=fecha fin 6=días para vencer 7=estado
        if f[0] != regional_actual:
            regional_actual = f[0]
            cantidad = sum(1 for x in filas if x[0] == regional_actual)
            print(f"\n--- {regional_actual} ({cantidad}) ---")
        if f[7] == "vencido":
            marca = f"🔴 VENCIDO (venció el {f[5]:%Y-%m-%d})"
        else:
            marca = f"🟠 POR RENOVAR (vence el {f[5]:%Y-%m-%d}, faltan {f[6]} días)"
        print(f"  [{f[4]}] {f[3]} | Centro [{f[1]}] {f[2]}")
        print(f"      {marca}")

    vencidos = sum(1 for x in filas if x[7] == "vencido")
    print(f"\nTotal: {len(filas)} ({len(filas) - vencidos} por renovar, {vencidos} vencidos)")
    ui.pausa()