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


def frequencia(inicio, fim):
    """Frequência de cada monitor ativo entre duas datas (inclusive).
    Conta como serviço cada dia em que a grade do monitor estava de serviço."""
    from datetime import timedelta

    dias_por_grade = {"A": 0, "B": 0}
    d = inicio
    while d <= fim:
        dias_por_grade[grade_do_dia(d)] += 1
        d += timedelta(days=1)
    contagens = {}
    for p in Presenca.objects.filter(data__range=(inicio, fim)):
        contagens.setdefault(p.monitor_id, {}).setdefault(p.situacao, 0)
        contagens[p.monitor_id][p.situacao] += 1
    linhas = []
    for m in Monitor.objects.filter(ativo=True):
        c = contagens.get(m.pk, {})
        servicos = dias_por_grade[m.grade]
        linhas.append({
            "monitor": m, "servicos": servicos,
            "presente": c.get("presente", 0), "atraso": c.get("atraso", 0),
            "falta": c.get("falta", 0), "dispensado": c.get("dispensado", 0),
            "sem_registro": max(0, servicos - sum(c.values())),
        })
    return linhas
