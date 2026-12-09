# ============================================================================
# renovacion_rc/renovacion.py  ->  MODELO DE RENOVACIÓN DE REGISTRO CALIFICADO
#
# Habla con la base de datos. No imprime menús ni pide input (eso es acciones.py).
# Patrón igual a usuarios/usuario.py: la clase Renovacion concentra el SQL.
#
# Trámite (simulado):
#   - Un registro por_renovar / vencido puede renovarse.
#   - Checklist tipo "condiciones" (REQUISITOS_RENOVACION), solo simulación.
#   - Al renovar se INSERTA un registro NUEVO con id_registro_anteriorFK = el viejo.
#   - Las autoevaluaciones del registro nuevo NO se crean solas.
# ============================================================================
import datetime
from dateutil.relativedelta import relativedelta
import config.conexion as conexion
import calidad.fechas as fechas

connect = conexion.conectar()
database = connect[0]
cursor = connect[1]


# Checklist simulado del paquete de renovación (NO son las 41 evidencias de AE).
# Idea del ingeniero: estructura tipo condiciones, solo simulación del trámite.
REQUISITOS_RENOVACION = [
    (1, "Acto administrativo / resolución de renovación"),
    (2, "Informe consolidado de autoevaluaciones del período"),
    (3, "Soportes de plan de mejoramiento (si aplica)"),
    (4, "Documentación administrativa del trámite ante el Ministerio"),
]


class Renovacion:
    # Modelo: datos del registro a renovar y operaciones sobre la base.

    def __init__(self, id_registro=None, codigo_nuevo=None, fecha_inicio=None,
                 id_usuario=None):
        self.id_registro = id_registro          # registro ANTERIOR (el que se renueva)
        self.codigo_nuevo = codigo_nuevo        # código del registro NUEVO
        self.fecha_inicio = fecha_inicio        # date: inicio de vigencia del nuevo
        self.id_usuario = id_usuario            # quién ejecuta el trámite
        self.id_nuevo = None                    # se llena tras renovar()

    # ------------------------------------------------------------------
    # Consultas
    # ------------------------------------------------------------------

    def listar_por_renovar(self, id_centro):
        # Registros del centro en estado por_renovar o vencido.
        # Devuelve lista de dicts para el menú.
        cursor.execute(
            """SELECT v.id_registro_calificado, v.codigo_registro, v.fecha_inicio,
                      v.fecha_fin, v.fecha_limite_renovacion, v.dias_para_vencer,
                      v.estado_registro, p.nombre_programa, p.id_programa
               FROM v_registro_estado v
               INNER JOIN programa p ON p.id_programa = v.id_programaFK
               WHERE p.id_centro_formacionFK = %s
                 AND v.estado_registro IN ('por_renovar', 'vencido')
               ORDER BY v.fecha_fin""",
            (id_centro,)
        )
        filas = cursor.fetchall()
        return [
            {
                "id": f[0],
                "codigo": f[1],
                "fecha_inicio": f[2],
                "fecha_fin": f[3],
                "fecha_limite": f[4],
                "dias_para_vencer": f[5],
                "estado": f[6],
                "programa": f[7],
                "id_programa": f[8],
            }
            for f in filas
        ]

    def datos_registro(self, id_registro):
        # Datos del registro + cuántas AE tiene y cuántas están cerradas.
        cursor.execute(
            """SELECT v.id_registro_calificado, v.codigo_registro, v.fecha_inicio,
                      v.fecha_fin, v.fecha_limite_renovacion, v.dias_para_vencer,
                      v.estado_registro, p.nombre_programa, p.id_programa,
                      p.id_centro_formacionFK
               FROM v_registro_estado v
               INNER JOIN programa p ON p.id_programa = v.id_programaFK
               WHERE v.id_registro_calificado = %s""",
            (id_registro,)
        )
        f = cursor.fetchone()
        if not f:
            return None

        cursor.execute(
            """SELECT COUNT(*),
                      SUM(estado_autoevaluacion = 'cerrada'),
                      SUM(estado_autoevaluacion = 'en_curso')
               FROM autoevaluacion
               WHERE id_registro_calificadoFK = %s""",
            (id_registro,)
        )
        ae = cursor.fetchone()
        total_ae = int(ae[0] or 0)
        cerradas = int(ae[1] or 0)
        en_curso = int(ae[2] or 0)

        # ¿Ya tiene un registro hijo (ya fue renovado)?
        cursor.execute(
            """SELECT id_registro_calificado, codigo_registro
               FROM registro_calificado
               WHERE id_registro_anteriorFK = %s
               LIMIT 1""",
            (id_registro,)
        )
        hijo = cursor.fetchone()

        return {
            "id": f[0],
            "codigo": f[1],
            "fecha_inicio": f[2],
            "fecha_fin": f[3],
            "fecha_limite": f[4],
            "dias_para_vencer": f[5],
            "estado": f[6],
            "programa": f[7],
            "id_programa": f[8],
            "id_centro": f[9],
            "ae_total": total_ae,
            "ae_cerradas": cerradas,
            "ae_en_curso": en_curso,
            "ya_renovado": hijo is not None,
            "codigo_hijo": hijo[1] if hijo else None,
        }

    def puede_renovarse(self, id_registro):
        # Reglas:
        #   - debe existir
        #   - estado por_renovar o vencido
        #   - no debe estar ya renovado (tener hijo)
        # Las AE cerradas se AVISAN pero no bloquean (centro atrasado puede renovar).
        # Devuelve (ok: bool, mensaje: str, datos: dict|None).
        datos = self.datos_registro(id_registro)
        if not datos:
            return False, "Ese registro no existe.", None

        if datos["ya_renovado"]:
            return False, (
                f"Este registro ya fue renovado (nuevo código: {datos['codigo_hijo']})."
            ), datos

        if datos["estado"] not in ("por_renovar", "vencido"):
            return False, (
                f"Solo se renuevan registros por_renovar o vencidos "
                f"(este está '{datos['estado']}')."
            ), datos

        msg = "OK"
        if datos["ae_cerradas"] < 2:
            msg = (
                f"Aviso: tiene {datos['ae_cerradas']} autoevaluación(es) cerrada(s) "
                f"de {datos['ae_total']} creadas "
                f"({datos['ae_en_curso']} en curso). Se puede renovar igual."
            )
        return True, msg, datos

    def listar_historial(self, id_centro):
        # Cadenas de renovación del centro (RC anterior → RC nuevo).
        cursor.execute(
            """SELECT ant.codigo_registro, ant.fecha_inicio, ant.fecha_fin,
                      nue.codigo_registro, nue.fecha_inicio, nue.fecha_fin,
                      p.nombre_programa
               FROM registro_calificado nue
               INNER JOIN registro_calificado ant
                   ON ant.id_registro_calificado = nue.id_registro_anteriorFK
               INNER JOIN programa p ON p.id_programa = nue.id_programaFK
               WHERE p.id_centro_formacionFK = %s
               ORDER BY nue.fecha_inicio DESC""",
            (id_centro,)
        )
        return [
            {
                "codigo_anterior": f[0],
                "inicio_anterior": f[1],
                "fin_anterior": f[2],
                "codigo_nuevo": f[3],
                "inicio_nuevo": f[4],
                "fin_nuevo": f[5],
                "programa": f[6],
            }
            for f in cursor.fetchall()
        ]

    # ------------------------------------------------------------------
    # Escritura
    # ------------------------------------------------------------------

    def fecha_fin_desde_inicio(self, fecha_inicio):
        # Vigencia 7 años - 1 día (igual que registros.agregar_registro_calificado).
        inicio = fechas.a_fecha(fecha_inicio)
        return inicio + relativedelta(years=fechas.VIGENCIA_ANIOS) - datetime.timedelta(days=1)

    def renovar(self):
        # Crea el registro NUEVO ligado al anterior.
        # Requiere: id_registro, codigo_nuevo, fecha_inicio (date).
        # NO hace commit. Devuelve [filas, self] como Usuario.registrar().
        if not self.id_registro or not self.codigo_nuevo or not self.fecha_inicio:
            return [0, self]

        ok, msg, datos = self.puede_renovarse(self.id_registro)
        if not ok:
            # Quien llama debe haber validado; por seguridad no insertamos
            return [0, self]

        inicio = fechas.a_fecha(self.fecha_inicio)
        fin = self.fecha_fin_desde_inicio(inicio)
        fecha_inicio = datetime.datetime.combine(inicio, datetime.time(0, 0, 0))
        fecha_fin = datetime.datetime.combine(fin, datetime.time(23, 59, 59))

        cursor.execute(
            """INSERT INTO registro_calificado
               (codigo_registro, fecha_inicio, fecha_fin,
                id_programaFK, id_registro_anteriorFK)
               VALUES (%s, %s, %s, %s, %s)""",
            (
                self.codigo_nuevo,
                fecha_inicio,
                fecha_fin,
                datos["id_programa"],
                self.id_registro,
            )
        )
        self.id_nuevo = cursor.lastrowid
        return [1, self]