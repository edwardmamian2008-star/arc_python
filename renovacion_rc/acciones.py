# ============================================================================
# renovacion_rc/acciones.py  ->  MENÚS Y FLUJO DE RENOVACIÓN DE RC
#
# "Director de orquesta": pide datos, muestra el checklist simulado y llama
# al modelo Renovacion. Patrón igual a usuarios/acciones.py.
#
# Las ALERTAS de renovación del menú de Calidad NO se tocan (solo avisan).
# Este módulo es el trámite de renovación (simulado).
# Se engancha desde Calidad como opción 8.
# ============================================================================
import config.conexion as conexion
from utils import ui
import calidad.fechas as fechas
from renovacion_rc.renovacion import Renovacion, REQUISITOS_RENOVACION


connect = conexion.conectar()
database = connect[0]


class Acciones:

    def menu(self, usuario):
        # Submenú de renovación de Registro Calificado.
        while True:
            print("""
===== RENOVACIÓN DE REGISTRO CALIFICADO =====
  1 - Ver registros por renovar
  2 - Renovar un registro (checklist simulado + crear RC nuevo)
  3 - Ver historial de renovaciones
  4 - Volver
""")
            opcion = input("Elige una opción: ").strip()
            if opcion == "1":
                self.ver_por_renovar(usuario)
            elif opcion == "2":
                self.renovar_registro(usuario)
            elif opcion == "3":
                self.ver_historial(usuario)
            elif opcion == "4":
                break
            else:
                print("Opción no válida")

    # ------------------------------------------------------------------
    # 1) Listar
    # ------------------------------------------------------------------

    def ver_por_renovar(self, usuario):
        modelo = Renovacion()
        lista = modelo.listar_por_renovar(usuario["id_centro"])
        if not lista:
            print("\nNo hay registros por renovar ni vencidos en tu centro.")
            ui.pausa()
            return

        print("\n===== REGISTROS POR RENOVAR / VENCIDOS =====")
        for i, r in enumerate(lista, 1):
            fin = fechas.a_fecha(r["fecha_fin"])
            print(f"  {i}. [{r['estado'].upper()}] {r['codigo']} — {r['programa']}")
            print(f"      Vence: {fin}  |  Faltan {r['dias_para_vencer']} días"
                  f"  ({fechas.texto_plazo(fin)})")
        ui.pausa()

    # ------------------------------------------------------------------
    # 2) Renovar
    # ------------------------------------------------------------------

    def renovar_registro(self, usuario):
        modelo = Renovacion()
        lista = modelo.listar_por_renovar(usuario["id_centro"])
        if not lista:
            print("\nNo hay registros por renovar ni vencidos en tu centro.")
            ui.pausa()
            return

        print("\n===== ELEGIR REGISTRO A RENOVAR =====")
        opciones = [(r["id"], f"{r['codigo']} — {r['programa']} [{r['estado']}]")
                    for r in lista]
        try:
            elegido = ui.elegir_opcion("Registros", opciones)
        except Exception:
            elegido = None
            for i, (rid, texto) in enumerate(opciones, 1):
                print(f"  {i}. {texto}")
            raw = input("Elige una opción (número): ").strip()
            if raw.isdigit() and 1 <= int(raw) <= len(opciones):
                elegido = opciones[int(raw) - 1][0]

        if elegido is None:
            return

        ok, mensaje, datos = modelo.puede_renovarse(elegido)
        if not datos:
            print(f"\n❌ {mensaje}")
            ui.pausa()
            return

        print(f"\nRegistro: {datos['codigo']} — {datos['programa']}")
        print(f"Estado: {datos['estado']}  |  "
              f"AE cerradas: {datos['ae_cerradas']}/{datos['ae_total']}")
        if not ok:
            print(f"❌ {mensaje}")
            ui.pausa()
            return
        if mensaje != "OK":
            print(f"⚠️  {mensaje}")

        # Checklist simulado (paquete de renovación)
        presentados = self.checklist_simulado()
        faltan = [p for p in presentados if not p["presentado"]]
        if faltan:
            print("\n⚠️  Faltan requisitos del paquete:")
            for p in faltan:
                print(f"   - {p['nombre']}")
            seguir = input("¿Continuar de todas formas? (si/no) [no]: ").strip().lower()
            if seguir not in ("si", "sí", "s"):
                print("Renovación cancelada.")
                ui.pausa()
                return

        codigo_nuevo = ui.pedir_texto("Código del registro NUEVO (ej: RC-2033-001)")
        inicio = fechas.pedir_fecha("Fecha de inicio del nuevo RC (resolución) AAAA-MM-DD [hoy]")
        fin = modelo.fecha_fin_desde_inicio(inicio)

        print(f"\nSe creará:")
        print(f"  Código:  {codigo_nuevo}")
        print(f"  Inicio:  {inicio}")
        print(f"  Fin:     {fin}   (7 años)")
        print(f"  Anterior: {datos['codigo']} (id {datos['id']})")
        conf = input("¿Confirmar renovación? (si/no) [no]: ").strip().lower()
        if conf not in ("si", "sí", "s"):
            print("Cancelado.")
            ui.pausa()
            return

        modelo.id_registro = elegido
        modelo.codigo_nuevo = codigo_nuevo
        modelo.fecha_inicio = inicio
        modelo.id_usuario = usuario.get("id")

        try:
            ui.barra_carga("Registrando renovación", duracion=0.8)
            filas, _ = modelo.renovar()
            if filas < 1:
                database.rollback()
                print("❌ No se pudo crear el registro nuevo.")
            else:
                database.commit()
                print(f"✅ Registro renovado.")
                print(f"   Nuevo: {codigo_nuevo} (id {modelo.id_nuevo})")
                print(f"   Ligado a: {datos['codigo']}")
                print("   Las autoevaluaciones del nuevo RC se crean después,")
                print("   en Autoevaluaciones → Crear autoevaluación.")
        except Exception as e:
            database.rollback()
            print(f"❌ Error al renovar: {e}")
        ui.pausa()

    # ------------------------------------------------------------------
    # 3) Historial
    # ------------------------------------------------------------------

    def ver_historial(self, usuario):
        modelo = Renovacion()
        cadena = modelo.listar_historial(usuario["id_centro"])
        if not cadena:
            print("\nNo hay renovaciones registradas en tu centro.")
            ui.pausa()
            return

        print("\n===== HISTORIAL DE RENOVACIONES =====")
        for c in cadena:
            print(f"  {c['codigo_anterior']}  →  {c['codigo_nuevo']}  ({c['programa']})")
            print(f"      {fechas.a_fecha(c['inicio_anterior'])}…{fechas.a_fecha(c['fin_anterior'])}"
                  f"  →  {fechas.a_fecha(c['inicio_nuevo'])}…{fechas.a_fecha(c['fin_nuevo'])}")
        ui.pausa()

    # ------------------------------------------------------------------
    # Checklist simulado
    # ------------------------------------------------------------------

    def checklist_simulado(self):
        # Simulación del paquete (tipo condiciones). No sube archivos reales.
        presentados = []
        print("\n===== PAQUETE DE RENOVACIÓN (simulado) =====")
        print("Marca cada requisito del trámite. Es simulación: no se guardan archivos.\n")
        for num, nombre in REQUISITOS_RENOVACION:
            resp = input(f"  [{num}] {nombre}\n      ¿Presentado? (si/no) [no]: ").strip().lower()
            if resp in ("si", "sí", "s"):
                soporte = input("      Nombre o referencia del soporte (opcional): ").strip() or None
                presentados.append({
                    "numero": num,
                    "nombre": nombre,
                    "presentado": True,
                    "soporte": soporte,
                })
            else:
                presentados.append({
                    "numero": num,
                    "nombre": nombre,
                    "presentado": False,
                    "soporte": None,
                })
        return presentados