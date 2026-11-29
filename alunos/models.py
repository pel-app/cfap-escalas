from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Aluno(models.Model):
    numero = models.PositiveIntegerField("número", unique=True)
    nome_guerra = models.CharField("nome de guerra", max_length=60)
    nome_completo = models.CharField("nome completo", max_length=150, blank=True)
    pelotao = models.CharField("pelotão", max_length=30, blank=True)
    ativo = models.BooleanField(
        "ativo", default=True,
        help_text="Desmarque para alunos desligados. Eles saem da escala, mas o histórico é mantido.",
    )

    class Meta:
        verbose_name = "aluno"
        verbose_name_plural = "alunos"
        ordering = ["numero"]

    def __str__(self):
        return f"Al {self.numero} {self.nome_guerra}"


class ImpedimentoQuerySet(models.QuerySet):
    def em(self, data):
        """Impedimentos que valem na data informada."""
        return self.filter(inicio__lte=data, fim__gte=data)


class Impedimento(models.Model):
    """Período em que o aluno não pode ser escalado.
    Registre apenas tipo e período: não lance diagnóstico ou CID."""

    TIPOS = [
        ("dispensa_medica", "Dispensa médica"),
        ("licenca", "Licença"),
        ("ferias", "Férias"),
        ("missao", "Missão externa"),
        ("baixa", "Baixa hospitalar"),
        ("outro", "Outro"),
    ]

    aluno = models.ForeignKey(Aluno, on_delete=models.CASCADE, related_name="impedimentos")
    tipo = models.CharField("tipo", max_length=20, choices=TIPOS)
    inicio = models.DateField("início")
    fim = models.DateField("término")
    documento = models.CharField(
        "documento", max_length=120, blank=True,
        help_text="Ex.: atestado nº, boletim interno, ordem de serviço.",
    )
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        verbose_name="registrado por",
    )
    criado_em = models.DateTimeField("registrado em", auto_now_add=True)

    objects = ImpedimentoQuerySet.as_manager()

    class Meta:
        verbose_name = "impedimento"
        verbose_name_plural = "impedimentos"
        ordering = ["inicio"]

    def __str__(self):
        return f"{self.aluno} · {self.get_tipo_display()} de {self.inicio:%d/%m} a {self.fim:%d/%m}"

    def clean(self):
        if self.inicio and self.fim and self.fim < self.inicio:
            raise ValidationError({"fim": "O término precisa ser igual ou posterior ao início."})
