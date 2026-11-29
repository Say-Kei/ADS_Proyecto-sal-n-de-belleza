from datetime import datetime, timedelta  # operaciones
from decimal import Decimal
from django.utils import timezone
from rest_framework.exceptions import (
    ValidationError,
    PermissionDenied,
    NotAuthenticated,
)
from django.db import transaction
from typing import List, Union
from django.db.models import QuerySet, Q
from django.contrib.auth import authenticate, password_validation
from django.contrib.auth.models import User
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError

from .models import (
    Establecimiento,
    PerfilUsuario,
    Categoria,
    Servicio,
    Cita,
    Factura,
    FacturaDetalle,
    DetallesCita,
    HorarioEstablecimiento,   # ahora se usa en validar_horario (días cerrados)
    HorarioTrabajador
)

from .permissions import (
    Rol,
    filtrar_query_por_user,
    obtener_establecimiento,
    obtener_perfil,
    obtener_rol,
)

from .validators import (validar_usuario_activo, 
                         validar_rol_permitido,
                         validator_establecimiento_activo,
                         validator_trabajador,
                         validator_servicio)
MENSAJE="Vuelva a intentar, revise su respuesta."

class AuthService: 
    @staticmethod
    def validar_credenciales(username_o_email: str, password: str) -> User:
        user = User.objects.filter(Q(email__iexact=username_o_email) | Q(username=username_o_email)).first()
        if not user:
            raise ValidationError("Credenciales inválidas.")
        
        if not user.check_password(password):
            raise ValidationError("Credenciales inválidas.")
        if not user.is_active:
            raise PermissionDenied("Esta cuenta de usuario se encuentra desactivada.")
        return user
    @staticmethod
    def autenticar_generar_tokens(username_o_email: str, password: str) -> dict:
        user=AuthService.validar_credenciales(username_o_email, password)
        perfil=getattr(user,'fperfil', None)
        es_super = user.is_superuser 
        if not es_super:
            if perfil is None:
                raise PermissionDenied("El usuario no tiene un perfil configurado en el sistema.")
            if not perfil.estado:
                raise PermissionDenied("Su perfil de trabajo/administrador está inactivo.")
            if perfil.establecimientof is None:
                raise PermissionDenied(
                    "El acceso a este establecimiento no existe. "
                    "Contacte al administrador de la plataforma."
                )
            if not perfil.establecimientof.estado:
                raise PermissionDenied(
                    "El acceso a este establecimiento se encuentra suspendido por falta de pago. "
                    "Contacte al administrador de la plataforma."
                    )
        rol = str(Rol.SUPERADMIN) if es_super else perfil.rol
        # El Superadmin no tiene salón: aquí quedaría en None.
        establecimiento = perfil.establecimientof if perfil and not es_super else None 
        nombre_completo = user.get_full_name() or user.username
 
        # Se crean los tokens y se les agregan datos extra (los "claims"), para
        # que la API sepa el rol y el salón sin consultar la base de datos.
        refresh = RefreshToken.for_user(user)
        refresh['rol'] = rol
        refresh['establecimiento_id'] = establecimiento.pk if establecimiento else None
        refresh['nombre_completo'] = nombre_completo
 
        return {
            "refresh": str(refresh),
            "access": str(refresh.access_token),
            "usuario": {
                "id": user.pk,
                "username": user.username,
                "email": user.email,
                "nombre_completo": nombre_completo,
                "rol": rol,
                "establecimiento_id": establecimiento.pk if establecimiento else None,
                "nombre_establecimiento": establecimiento.nombre if establecimiento else 'Plataforma',
            }
        }
    # todo o nada: si algo falla, NO se guarda el usuario a medias
    @staticmethod
    @transaction.atomic    
    def registrar_personal(
        solicitante: User,
        username: str,
        email: str,
        password: str,
        first_name: str,
        last_name: str,
        establecimiento: Establecimiento,
        rol: str,
        porcentaje_comision=Decimal('0.00'),
        telefono=None
    ) -> PerfilUsuario:
        """Da de alta a un ADMIN_NEGOCIO, ASISTENTE o TRABAJADOR en un establecimiento."""
        # El personal debe tener un rol de los que pertenecen a un salón.
        validar_rol_permitido(solicitante, 
                              ( Rol.ADMIN_NEGOCIO)
                              )
        if establecimiento is None:
            raise ValidationError("El personal debe pertenecer a un establecimiento.")
        
        ServiceEstablecimiento.validar_establecimiento_activo(establecimiento, solicitante)

        if rol not in PerfilUsuario.ROLES_CON_ESTABLECIMIENTO:
            raise ValidationError(
                f"El rol '{rol}' no es válido."
            )
        # __iexact = comparar sin distinguir mayúsculas ("Ana" y "ana" son lo mismo).
        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError(f"El nombre de usuario '{username}' ya está registrado.")
        if email and User.objects.filter(email__iexact=email).exists():
            raise ValidationError(f"El correo electrónico '{email}' ya se encuentra en uso.")
 
        candidato = User(username=username, email=email, first_name=first_name, last_name=last_name)
        password_validation.validate_password(password, candidato)
 
        # create_user guarda la contraseña ENCRIPTADA (hash), nunca en texto plano.
        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name
        )
        # Se crea el perfil con el rol y el salón. Al guardarse, PerfilUsuario.save()
        # valida el rol y ajusta is_staff automáticamente (ver models.py).
        return PerfilUsuario.objects.create(
            usuariof=user,
            establecimientof=establecimiento,
            rol=rol,
            porcentaje_comision=porcentaje_comision,
            telefono=telefono,
            estado=True
        )
 
    @staticmethod
    def cerrar_sesion(refresh_token_str: str) -> bool:
        try:
            token = RefreshToken(refresh_token_str)
            token.blacklist()
            return True
        except TokenError as err:
            raise ValidationError("El token proporcionado no es válido o ya ha expirado.") from err

class ServiceEstablecimiento:
    #El servicio existe, está activo y es del salón.
    @staticmethod
    def _validar_tipo_establecimiento(establecimiento: Establecimiento):
        if not isinstance(establecimiento, Establecimiento):
            raise ValidationError(f"{MENSAJE}")

    @staticmethod
    def validar_establecimiento_activo(establecimiento: Establecimiento,
                                       usuario)-> bool:
        validar_usuario_activo(usuario)
        ServiceEstablecimiento._validar_tipo_establecimiento(establecimiento)

        if usuario.is_superuser:
            return True
        
        else:
            validator_establecimiento_activo(establecimiento)
        
            try:
                perfil = usuario.fperfil
            except PerfilUsuario.DoesNotExist:
                raise PermissionDenied(f"{MENSAJE}")
            
            if perfil.establecimientof != establecimiento.pk:
                raise PermissionDenied(f"{MENSAJE}")

        return True
    #El salón está abierto ese día y el servicio termina antes del cierre.
    @staticmethod
    def horario_establecimiento(establecimiento, fecha_cita, hora_inicio, duracion:int)-> bool:
        inicio_cita = FechaCita.obtener_fecha_cita(fecha_cita, hora_inicio)
        Mensaje_horario="Elige otro horario, ese dia no hay disponibilidad"
        fin_cita = inicio_cita + timedelta(minutes=duracion)
        hora_fin = fin_cita.time()

        if fin_cita.date() > fecha_cita:
            raise ValidationError(f"{MENSAJE}")

        horario_establecimiento = HorarioEstablecimiento.objects.filter(
            establecimientof=establecimiento,
            dia_semana=fecha_cita.isoweekday()
        ).first()
        if horario_establecimiento:
            if HorarioEstablecimiento.cerrado:
                raise ValidationError(f"{Mensaje_horario}")
            if horario_establecimiento.hora_apertura and horario_establecimiento.hora_cierre:
                if hora_inicio < horario_establecimiento.hora_apertura or hora_fin > horario_establecimiento.hora_cierre:
                    raise ValidationError(f"{Mensaje_horario}")
        return True
    
class FechaCita:
    @staticmethod
    def obtener_fecha_cita(fecha_cita, hora_inicio) -> datetime:
        fecha = datetime.combine(fecha_cita, hora_inicio)
        if timezone.is_native(fecha):
            return timezone.make_aware
        return fecha

    @staticmethod
    def sumar_minutos(fecha_cita, hora, minutos:int):
        inicio_cita = FechaCita.obtener_fecha_cita(fecha_cita, hora)
        return (inicio_cita + timedelta(minutes=minutos)).time()

    @staticmethod
    def horas_faltantes(fecha_cita, hora_inicio) -> float:
        inicio_cita = FechaCita.obtener_fecha_cita(fecha_cita, hora_inicio)
        ahora= timezone.now()
        faltantes= inicio_cita - ahora
        return faltantes.total_seconds()/3600

    @staticmethod
    def anticipacionMinima(fecha_cita, hora_inicio, anticipacion: int = 1):
        horasAnticipadas = FechaCita.horas_faltantes(fecha_cita, hora_inicio)
        horasRequeridas = anticipacion * 24

        if horasAnticipadas < horasRequeridas:
            raise ValidationError(f"Se requiere una anticipación de al menos {anticipacion} días para agendar.")
        return True

    @staticmethod
    def fechaMinimaParaCancelar(fecha_cita, hora_inicio, hora_limite: int = 24) -> bool:
        fechaCancelar = FechaCita.horas_faltantes(fecha_cita, hora_inicio)
        return fechaCancelar > hora_limite

#revisado    
class ServiceServicioTrabajador:
    #El trabajador que eligió el cliente es del salón y está capacitado.
    @staticmethod
    def validar_multicliente(
            servicios: Union[Servicio, List[Servicio], QuerySet],
            establecimiento: Establecimiento,
            trabajador: PerfilUsuario = None,
    ) -> bool:

        ServiceEstablecimiento.validar_establecimiento_activo(establecimiento, trabajador)

        trabajador_valido = validator_trabajador(trabajador, establecimiento)
        
        if not trabajador_valido:
            nombre_establecimiento = getattr(establecimiento, 'nombre', 'desconocido')
            raise ValidationError(
                f"El trabajador no pertenece al establecimiento '{nombre_establecimiento}'."
            )
        
        if isinstance(servicios, Servicio):
            lista_servicios = [servicios]
        else:
            lista_servicios = list(servicios)
        if not lista_servicios:
            raise ValidationError("No se proporcionaron servicios para validar.")

        for servicio in lista_servicios:
            validator_servicio(servicio, establecimiento)

            if trabajador:
                asociacion_servicio_trabajador = servicio.trabajadoresf.filter(
                    pk=trabajador.pk,
                    estado=True
                ).exists()

                if not asociacion_servicio_trabajador:
                    nombre_servicio = getattr(servicio, 'nombre', 'desconocido')
                    raise ValidationError(
                        f"El trabajador no está capacitado para el servicio '{nombre_servicio}'."
                    )

        return True
#El trabajador está libre a esa hora (sin choques)
