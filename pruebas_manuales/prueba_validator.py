from django.db import transaction
from agendaSalon.models import Establecimiento
from agendaSalon.validators import validator_establecimiento_activo   # ajusta si tu archivo se llama distinto

with transaction.atomic():
    activo = Establecimiento.objects.create(
        nombre="Salon Activo", direccion="Calle 1",
        telefono="3000000000", correo="activo@salon.com",
    )
    inactivo = Establecimiento.objects.create(
        nombre="Salon Inactivo", direccion="Calle 2",
        telefono="3000000001", correo="inactivo@salon.com", estado=False,
    )
    inexistente = Establecimiento(pk=999999)   # existe en memoria, no en la base de datos

    for nombre, est in [("activo", activo), ("inactivo", inactivo),
                        ("inexistente", inexistente), ("None", None)]:
        try:
            r = validator_establecimiento_activo(est)
            print(f"{nombre:12} -> devolvió {r!r}")
        except Exception as e:
            print(f"{nombre:12} -> {type(e).__module__}.{type(e).__name__}: {getattr(e, 'detail', e)}")

    transaction.set_rollback(True)