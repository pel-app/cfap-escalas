from django.conf import settings
from django.db import models

from core.models import Configuracao


class Monitor(models.Model):
    POSTOS = [
        ("Sd PM", "Soldado"),
        ("Cb PM", "Cabo"),
        ("3º Sgt PM", "3º Sargento"),
        ("2º Sgt PM", "2º Sargento"),
        ("1º Sgt PM", "1º Sargento"),
        ("Subten PM", "Subtenente"),
        ("2º Ten PM", "2º Tenente"),
        ("1º Ten PM", "1º Tenente"),
    ]
    GRADES = [("A", "Grade A"), ("B", "Grade B")]

    posto = models.CharField("posto/graduação", max_length=20, choices=POSTOS)
    nome_guerra = models.CharField("nome de guerra", max_length=60)
    matricula = models.CharField("matrícula", max_length=20, blank=True)
    grade = models.CharField("grade", max_length=1, choices=GRADES)
    ativo = models.BooleanField("ativo", default=True)

    class Meta:
        verbose_name = "monitor"
        verbose_name_plural = "monitores"
        ordering = ["grade", "nome_guerra"]

    def __str__(self):
        return f"{self.posto} {self.nome_guerra}"


class Presenca(models.Model):
    SITUACOES = [
        ("presente", "Presente"),
        ("atraso", "Atraso"),
        ("falta", "Falta"),
        ("dispensado", "Dispensado"),
    ]

    monitor = models.ForeignKey(Monitor, on_delete=models.CASCADE, related_name="presencas")
    data = models.DateField("data", db_index=True)
    situacao = models.CharField("situação", max_length=12, choices=SITUACOES)
    observacao = models.CharField("observação", max_length=200, blank=True)
    registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        verbose_name="registrado por",
    )
    registrado_em = models.DateTimeField("registrado em", auto_now=True)

    class Meta:
        verbose_name = "presença"
        verbose_name_plural = "presenças"
        ordering = ["-data", "monitor__nome_guerra"]
        constraints = [
            models.UniqueConstraint(fields=["monitor", "data"], name="presenca_unica_por_dia"),
        ]

    def __str__(self):
        return f"{self.monitor} · {self.data:%d/%m/%Y} · {self.get_situacao_display()}"


def grade_do_dia(data):
    """Diz qual grade ('A' ou 'B') está de serviço na data.
    As grades se revezam a cada dia a partir da data de referência."""
    ref = Configuracao.atual().data_referencia_grade_a
    return "A" if (data - ref).days % 2 == 0 else "B"
