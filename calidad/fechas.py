# ============================================================================
# calidad/fechas.py  ->  REGLAS Y AYUDAS DE FECHAS (no usa la base de datos)
#   - el registro calificado dura 7 años
#   - 2 autoevaluaciones, cada una de 2,5 años (30 meses): a los 30 y 60 meses
#   - la señal de renovación (367 días antes del fin) la calcula MySQL sola
# ============================================================================
import datetime
from dateutil.relativedelta import relativedelta

VIGENCIA_ANIOS = 7
MESES_POR_AUTOEVALUACION = 30
NUMEROS_AUTOEVALUACION = (1, 2)


def pedir_fecha(mensaje, obligatoria=False):
    # Pide una fecha y repite hasta que sea válida (AAAA-MM-DD).
    # Si se deja vacía: usa hoy, salvo que sea obligatoria (entonces la vuelve a pedir).
    while True:
        texto = input(mensaje + ": ").strip()
        if not texto and not obligatoria:
            return datetime.date.today()
        try:
            return datetime.datetime.strptime(texto, "%Y-%m-%d").date()
        except ValueError:
            print("Fecha no válida. Usa el formato AAAA-MM-DD (ej: 2026-01-15).")


def a_fecha(valor):
    # La base devuelve DATETIME (fecha + hora); aquí se deja solo la fecha.
    return valor.date() if isinstance(valor, datetime.datetime) else valor


def fecha_de_autoevaluacion(inicio, numero):
    # Autoevaluación 1 -> inicio + 30 meses; autoevaluación 2 -> inicio + 60 meses
    return inicio + relativedelta(months=MESES_POR_AUTOEVALUACION * numero)