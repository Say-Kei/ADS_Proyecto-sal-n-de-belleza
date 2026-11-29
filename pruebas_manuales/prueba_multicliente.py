from decimal import Decimal
from django.utils import timezone
from django.contrib.auth.models import User
from django.db import transaction

from agendaSalon .services import ServiceServicioTrabajador
from agendaSalon .models import Establecimiento, Categoria, Servicio, PerfilUsuario



with transaction.atomic():
    est = Establecimiento.objects.create(
        nombre="Salon A", direccion="Calle 1", telefono="3000000000", correo="a@salon.com")
    otro = Establecimiento.objects.create(
        nombre="Salon B", direccion="Calle 2", telefono="3000000001", correo="b@salon.com")
    cat = Categoria.objects.create(establecimientof=est, nombre="Cabello")
    cat_otro = Categoria.objects.create(establecimientof=otro, nombre="Unas")
    s1 = Servicio.objects.create(categoriaf=cat, nombre="Tinte", precio=Decimal("50000"), duracion_minutos=90)
    s2 = Servicio.objects.create(categoriaf=cat, nombre="Corte", precio=Decimal("30000"), duracion_minutos=60)
    ajeno = Servicio.objects.create(categoriaf=cat_otro, nombre="Manicure", precio=Decimal("20000"), duracion_minutos=45)
    user = User.objects.create_user(username="trab_prueba", password="Prueba-12345")
    perfil = PerfilUsuario.objects.create(
        usuariof=user, establecimientof=est, rol=PerfilUsuario.RolChoices.TRABAJADOR)
    s1.trabajadoresf.add(perfil)
    s2.trabajadoresf.add(perfil)

    casos = [
        ("A  lista de 2, sin trabajador", [s1, s2], None),
        ("B  un servicio, sin trabajador", s1, None),
        ("C  lista de 2, con trabajador capacitado", [s1, s2], perfil),
        ("D  un servicio, con trabajador capacitado", s1, perfil),
        ("E  servicio de otro salon", [ajeno], None),
    ]
    for nombre, servicios, trabajador in casos:
        try:
            r = ServiceServicioTrabajador.validar_multicliente(servicios, est, trabajador)
            print(f"{nombre:45} -> devolvio {r!r}")
        except Exception as e:
            print(f"{nombre:45} -> {type(e).__name__}: {getattr(e, 'detail', e)}")

    transaction.set_rollback(True)