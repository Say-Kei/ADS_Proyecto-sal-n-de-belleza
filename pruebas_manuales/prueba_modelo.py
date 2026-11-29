from datetime import date, time
from decimal import Decimal
from django.contrib.auth.models import User
from django.db import transaction
from agendaSalon.models import (
    Establecimiento, Categoria, Servicio, PerfilUsuario, Cita, DetallesCita,
)


def comprobar(nombre, obtenido, esperado):
    estado = "OK   " if obtenido == esperado else "FALLA"
    print(f"{estado} | {nombre}: obtenido={obtenido!r}  esperado={esperado!r}")


with transaction.atomic():
    # --- Datos de ejemplo (se deshacen al final) ---
    est = Establecimiento.objects.create(
        nombre="Salon de Prueba", direccion="Calle 1",
        telefono="3000000000", correo="prueba@salon.com",
    )
    cat = Categoria.objects.create(establecimientof=est, nombre="Cabello")
    tinte = Servicio.objects.create(
        categoriaf=cat, nombre="Tinte", precio=Decimal("50000"), duracion_minutos=90,
    )
    corte = Servicio.objects.create(
        categoriaf=cat, nombre="Corte", precio=Decimal("30000"), duracion_minutos=60,
    )
    usuario = User.objects.create_user(username="trabajadora_prueba", password="Prueba-12345")
    perfil = PerfilUsuario.objects.create(
        usuariof=usuario, establecimientof=est, rol=PerfilUsuario.RolChoices.TRABAJADOR,
    )
    tinte.trabajadoresf.add(perfil)
    corte.trabajadoresf.add(perfil)
    cita = Cita.objects.create(
        nombre_establecimientof=est, nombre_cliente="Laura",
        correo_cliente="laura@mail.com", telefono_cliente="3001234567",
    )

    # --- A: la hora de fin se calcula y se guarda ---
    print("\nPrueba A: 10:00 + 90 min")
    d1 = DetallesCita.objects.create(
        citaf=cita, serviciof=tinte, trabajador=perfil,
        fecha_cita=date(2026, 12, 10), hora_inicio=time(10, 0),
    )
    d1.refresh_from_db()   # lee lo que quedó guardado en la base de datos
    comprobar("duracion_minutos", d1.duracion_minutos, 90)
    comprobar("hora_fin", d1.hora_fin, time(11, 30))

    # --- B: un servicio que cruza la medianoche ---
    print("\nPrueba B: 23:30 + 60 min")
    d2 = DetallesCita.objects.create(
        citaf=cita, serviciof=corte, trabajador=perfil,
        fecha_cita=date(2026, 12, 11), hora_inicio=time(23, 30),
    )
    d2.refresh_from_db()
    print("hora_fin guardada:", d2.hora_fin)
    comprobar("hora_fin es menor que hora_inicio (cruza medianoche)",
              d2.hora_fin < d2.hora_inicio, True)

    # --- C: la duración se congela al crear ---
    print("\nPrueba C: el servicio pasa a durar 120 min y se vuelve a guardar el detalle")
    Servicio.objects.filter(pk=tinte.pk).update(duracion_minutos=120)
    d1 = DetallesCita.objects.get(pk=d1.pk)   # se vuelve a leer para no usar el servicio en memoria
    d1.estado = 'COMPLETADA'
    d1.save()
    d1.refresh_from_db()
    comprobar("duracion_minutos sigue congelada", d1.duracion_minutos, 90)
    comprobar("hora_fin sigue congelada", d1.hora_fin, time(11, 30))

    transaction.set_rollback(True)   # deshace todo lo creado arriba

print("\nSobraron datos de prueba?", Establecimiento.objects.filter(nombre="Salon de Prueba").exists())