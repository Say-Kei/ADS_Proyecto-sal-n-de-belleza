from django.core.exceptions import PermissionDenied, ValidationError

from .permissions import (
    roles_permitidos,
    Rol
)

def validar_usuario_activo(usuario):
    if usuario is None:
        raise ValidationError("No existe")
    elif not getattr(usuario, 'is_authenticated', False):
        raise ValidationError("No esta autentificado")
    elif not usuario.is_active:
        raise ValidationError("No esta activo el usuario")
    return True

def validar_rol_permitido(solicitante, roles_permitidos):
    roles_solicitados=obtener_rol(solicitante)
    

    if not roles_solicitados in roles_permitidos:
        raise PermissionDenied("Error de autorizacion")
    return True