from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Companhia(models.Model):
    """Ex.: 2ª CIA (6º ao 10º pelotão)."""

    nome = models.CharField("nome", max_length=30, unique=True, help_text="Ex.: 2ª CIA")
    ordem = models.PositiveSmallIntegerField("ordem", default=0)

    class Meta:
        verbose_name = "companhia"
        verbose_name_plural = "companhias"
        ordering = ["ordem", "nome"]

    def __str__(self):
        return self.nome

    @property
    def faixa_pelotoes(self):
        nums = list(self.pelotoes.filter(ativo=True).values_list("numero", flat=True))
        if not nums:
            return "—"
        return f"{min(nums)}° AO {max(nums)}° PEL"


class Pelotao(models.Model):
    numero = models.PositiveSmallIntegerField("número", unique=True)
    companhia = models.ForeignKey(
        Companhia, on_delete=models.SET_NULL, null=True, blank=True, related_name="pelotoes"
    )
    turma = models.CharField("turma", max_length=40, blank=True, help_text="Ex.: CFP 2026/2027")
    ativo = models.BooleanField("ativo", default=True)

    class Meta:
        verbose_name = "pelotão"
        verbose_name_plural = "pelotões"
        ordering = ["numero"]

    def __str__(self):
        return f"{self.numero}° PELOTÃO"


class Aluno(models.Model):
    numero = models.PositiveIntegerField(
        "número", unique=True,
        help_text="Número do aluno. Os primeiros dígitos indicam o pelotão (ex.: 1018 = 10º pelotão).",
    )
    nome_guerra = models.CharField("nome de guerra", max_length=60)
    nome_completo = models.CharField("nome completo", max_length=150, blank=True)
    pelotao = models.ForeignKey(Pelotao, on_delete=models.PROTECT, related_name="alunos", null=True, blank=True)
    prefixo = models.CharField("prefixo", max_length=20, default="AL SD PM")
    ativo = models.BooleanField(
        "ativo", default=True,
        help_text="Desmarque para alunos desligados. Eles saem da escala, mas o histórico é mantido.",
    )

    class Meta:
        verbose_name = "aluno"
        verbose_name_plural = "alunos"
        ordering = ["numero"]

    def __str__(self):
        return f"{self.prefixo} {self.numero} {self.nome_guerra}"

    @property
    def companhia(self):
        return self.pelotao.companhia if self.pelotao_id else None


def pelotao_do_numero(numero):
    """Regra do CFAP: o número sem os dois últimos dígitos é o pelotão (602 → 6, 1018 → 10)."""
    return numero // 100


# Depois do último dia da alteração o aluno ainda tem MAIS UM DIA fora da escala (regra do CFAP):
# DM de 06 a 08 → 09 é o dia a mais → pode ser escalado a partir de 10.
DIA_A_MAIS = 1


class ImpedimentoQuerySet(models.QuerySet):
    def em(self, data):
        """Impedimentos que valem na data informada (inclui o dia a mais depois do término)."""
        from datetime import timedelta
        return self.filter(inicio__lte=data, fim__gte=data - timedelta(days=DIA_A_MAIS))


class Impedimento(models.Model):
    """Período em que o aluno não pode ser escalado.
    Registre apenas tipo e período: não lance diagnóstico ou CID."""

    TIPOS = [
        ("dispensa_medica", "DM (Dispensa Médica)"),
        ("fora_cfap", "Fora do CFAP"),
        ("licenca", "Licença"),
        ("ferias", "Férias"),
        ("missao", "Missão / representação"),
        ("baixa", "Baixa hospitalar"),
        ("luto", "Luto / núpcias"),
        ("outro", "Outro motivo"),
    ]
    # nome curto que aparece no motivo do bloqueio (ex.: "DM até 29/11")
    CURTO = {"dispensa_medica": "DM", "fora_cfap": "Fora do CFAP", "licenca": "Licença", "ferias": "Férias",
             "missao": "Missão", "baixa": "Baixa hospitalar", "luto": "Luto / núpcias", "outro": "Outro"}

    aluno = models.ForeignKey(Aluno, on_delete=models.CASCADE, related_name="impedimentos")
    tipo = models.CharField("tipo", max_length=20, choices=TIPOS)
    inicio = models.DateField("início")
    fim = models.DateField("término")
    detalhe = models.CharField(
        "detalhe", max_length=80, blank=True,
        help_text="Ex.: curso externo, representação. Não lance diagnóstico ou CID.",
    )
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

    @property
    def tipo_curto(self):
        return self.CURTO.get(self.tipo, self.get_tipo_display())

    @property
    def volta_em(self):
        """Primeiro dia em que o aluno pode ser escalado de novo."""
        from datetime import timedelta
        return self.fim + timedelta(days=1 + DIA_A_MAIS)

    @property
    def motivo(self):
        """Texto do bloqueio, como na tela: “DM — curso até 29/11 (pode a partir de 30/11)”."""
        det = f" — {self.detalhe}" if self.detalhe else ""
        return f"{self.tipo_curto}{det} até {self.fim:%d/%m} (pode a partir de {self.volta_em:%d/%m})"

    def motivo_em(self, data):
        """Motivo na data: depois do término, é o dia a mais."""
        if data > self.fim:
            return f"Dia a mais depois de {self.tipo_curto} (terminou {self.fim:%d/%m}; pode a partir de {self.volta_em:%d/%m})"
        return self.motivo

    def clean(self):
        if self.inicio and self.fim and self.fim < self.inicio:
            raise ValidationError({"fim": "O término precisa ser igual ou posterior ao início."})
