from rest_framework.exceptions import (
    ValidationError,
    PermissionDenied,
    NotAuthenticated,
)


"""views.py        → serializers.py, services.py
    serializers.py  → models.py, validators.py
    services.py     → permissions.py, validators.py, models.py
    validators.py   → permissions.py
    permissions.py  → models.py
    models.py       → (nada de tu proyecto)"""

from .permissions import (
    obtener_rol,
     
)
from .models import(
    Establecimiento,
    PerfilUsuario,
    Servicio
)
MENSAJE = "Intente con otra informacion :("

def validar_usuario_activo(usuario):
    if usuario is None:
        raise ValidationError("No existe")
    elif not getattr(usuario, 'is_authenticated', False):
        raise ValidationError("No esta autentificado")
    elif not usuario.is_active:
        raise ValidationError("No esta activo el usuario")
    return True

def validar_rol_permitido(solicitante, roles):
    roles_solicitados=obtener_rol(solicitante)
    

    if roles_solicitados not in roles:
        raise PermissionDenied("Error de autorizacion")
    return True

def validator_establecimiento_activo(establecimiento: Establecimiento):
    
    if establecimiento is None:
        raise ValidationError(MENSAJE) 
    est_activo=Establecimiento.objects.filter(
        pk=establecimiento.pk,
        estado=True
        ).exists()
    if not est_activo:
        raise ValidationError(MENSAJE) 
    return True

def validator_trabajador(trabajador: PerfilUsuario,
                         establecimiento: Establecimiento):

    if not trabajador.rol != PerfilUsuario.RolChoices.TRABAJADOR:
        raise ValidationError(MENSAJE)

    if not trabajador:
        raise ValidationError(MENSAJE)

    if trabajador:
        trabajador_ac = PerfilUsuario.objects.filter(
            pk=trabajador.pk,
            estado=True,
            establecimientof=establecimiento,
            usuariof__is_active = True
        ).exists()

        if not trabajador_ac:
            raise ValidationError(MENSAJE)

        if trabajador_ac is None:
            raise ValidationError(MENSAJE)
    return True

def validator_servicio(servicio: Servicio, establecimiento: Establecimiento):
    servicio_valido = Servicio.objects.filter(
            pk=servicio.pk,
            estado=True,
            categoriaf__estado=True,
            categoriaf__establecimientof=establecimiento
        ).exists()
    if not servicio_valido:
        raise ValidationError(MENSAJE)
    return True

