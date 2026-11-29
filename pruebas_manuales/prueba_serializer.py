import uuid
from agendaSalon.serializers import CrearCitaSerializer   # ajusta si tu archivo se llama distinto


def items(ids):
    return [{"servicio": i, "fecha": "2026-12-10", "hora": "10:00"} for i in ids]


def datos(ids):
    return {
        "establecimiento_uuid": str(uuid.uuid4()),   # UUID falso a propósito
        "nombre_cliente": "Laura",
        "correo_cliente": "laura@mail.com",
        "telefono_cliente": "3001234567",
        "lista_detalle": items(ids),
    }


casos = [
    ("lista vacia", []),
    ("un item", [5]),
    ("duplicado (5 y 5)", [5, 5]),
    ("10 distintos", list(range(1, 11))),
    ("11 distintos", list(range(1, 12))),
]

for nombre, ids in casos:
    s = CrearCitaSerializer(data=datos(ids))
    valido = s.is_valid()
    print(f"\n{nombre}: is_valid={valido}")
    print("   errores:", dict(s.errors))