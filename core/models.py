from django.conf import settings
from django.db import models


class Configuracao(models.Model):
    """Parâmetros gerais do sistema. Existe um único registro (id=1),
    editável em Administração > Configuração."""

    data_referencia_grade_a = models.DateField(
        "Dia em que a Grade A está de serviço",
        help_text="Qualquer dia em que a Grade A trabalhou ou vai trabalhar. "
        "As grades se revezam a cada dia a partir dele.",
    )
    folga_minima = models.PositiveSmallIntegerField(
        "Folga mínima entre serviços (dias)",
        default=2,
        help_text="Dias que o aluno deve folgar antes e depois de um serviço.",
    )
    dias_alerta_cautela = models.PositiveSmallIntegerField(
        "Alertar material em cautela após (dias)",
        default=2,
    )

    class Meta:
        verbose_name = "configuração"
        verbose_name_plural = "configuração"

    def __str__(self):
        return "Configuração do sistema"

    @classmethod
    def atual(cls):
        """Devolve a configuração, criando com valores padrão se não existir."""
        from django.utils import timezone

        obj, _ = cls.objects.get_or_create(
            pk=1, defaults={"data_referencia_grade_a": timezone.localdate()}
        )
        return obj


class RegistroAlteracao(models.Model):
    """Trilha de auditoria: o que foi alterado, quando e por quem."""

    CATEGORIAS = [
        ("escala", "Escala de alunos"),
        ("presenca", "Presença de monitores"),
        ("impedimento", "Impedimentos"),
        ("material", "Material"),
        ("cadastro", "Cadastros"),
        ("acesso", "Acessos e delegações"),
        ("sistema", "Configuração e sistema"),
    ]

    momento = models.DateTimeField("momento", auto_now_add=True, db_index=True)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="usuário",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    texto = models.CharField("descrição", max_length=500)
    categoria = models.CharField("tipo", max_length=12, choices=CATEGORIAS, default="sistema", db_index=True)

    class Meta:
        verbose_name = "registro de alteração"
        verbose_name_plural = "registro de alterações"
        ordering = ["-momento", "-id"]

    def __str__(self):
        return self.texto


def registrar(usuario, texto, categoria="sistema"):
    """Grava uma linha no registro de alterações.
    Use em toda ação que muda dados (escala, presença, cautela...).
    categoria: escala, presenca, impedimento, material, cadastro ou sistema."""
    if usuario is not None and not getattr(usuario, "is_authenticated", False):
        usuario = None
    deleg = getattr(usuario, "_via_delegacao", None)
    if deleg is not None:
        from acessos.models import nome_usuario

        texto = f"{texto} · por delegação de {nome_usuario(deleg.delegante)}"
    return RegistroAlteracao.objects.create(usuario=usuario, texto=texto[:500], categoria=categoria)
