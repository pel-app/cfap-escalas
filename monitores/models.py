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
    GRADES = [("A", "Grade A"), ("B", "Grade B"), ("C", "Grade C"), ("D", "Grade D"), ("E", "Expediente (seg a sex)")]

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


class Permuta(models.Model):
    """Troca de serviço: num dia, um monitor sai e outro entra no lugar dele."""

    data = models.DateField("data", db_index=True)
    sai = models.ForeignKey(Monitor, on_delete=models.PROTECT, related_name="+", verbose_name="sai (estava escalado)")
    entra = models.ForeignKey(Monitor, on_delete=models.PROTECT, related_name="+", verbose_name="entra no lugar")
    motivo = models.CharField("motivo", max_length=150, blank=True)
    registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="registrado por"
    )
    registrado_em = models.DateTimeField("registrado em", auto_now_add=True)

    class Meta:
        verbose_name = "permuta"
        verbose_name_plural = "permutas"
        ordering = ["-data"]
        constraints = [models.UniqueConstraint(fields=["data", "sai"], name="permuta_unica_por_monitor")]

    def __str__(self):
        return f"{self.data:%d/%m} · sai {self.sai}, entra {self.entra}"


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


LETRAS = "ABCD"


def grade_do_dia(data, cfg=None):
    """Qual grade de revezamento ('A', 'B', 'C' ou 'D') está de serviço na data."""
    cfg = cfg or Configuracao.atual()
    n = cfg.estilo_grade
    return LETRAS[(data - cfg.data_referencia_grade_a).days % n]


def e_dia_de_expediente(data):
    from escalas.models import Feriado

    return data.weekday() < 5 and not Feriado.objects.filter(data=data).exists()


def monitores_de_servico(data):
    """Monitores que devem trabalhar na data: grade do dia + expediente (dias úteis),
    aplicando as permutas (quem saiu fica de fora, quem entrou é incluído)."""
    g = grade_do_dia(data)
    grades = [g] + (["E"] if e_dia_de_expediente(data) else [])
    escalados = list(Monitor.objects.filter(ativo=True, grade__in=grades))
    permutas = list(Permuta.objects.filter(data=data).select_related("sai", "entra"))
    saem = {p.sai_id: p for p in permutas}
    resultado = []
    for m in escalados:
        if m.pk in saem:
            continue
        m.permuta = None
        resultado.append(m)
    for p in permutas:
        if p.entra_id not in {m.pk for m in resultado}:
            p.entra.permuta = p
            resultado.append(p.entra)
    return resultado


def frequencia(inicio, fim):
    """Frequência de cada monitor ativo entre duas datas (inclusive).
    Conta como serviço cada dia em que a grade do monitor estava de serviço."""
    from datetime import timedelta

    cfg = Configuracao.atual()
    dias_por_grade = {letra: 0 for letra in "ABCDE"}
    d = inicio
    while d <= fim:
        dias_por_grade[grade_do_dia(d, cfg)] += 1
        if e_dia_de_expediente(d):
            dias_por_grade["E"] += 1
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
