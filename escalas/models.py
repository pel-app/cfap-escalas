from django.db import models

from alunos.models import Aluno


class Funcao(models.Model):
    """Função da escala de alunos (Aluno de Dia, Auxiliar, Plantão...).
    Cadastre e ajuste em Administração > Funções."""

    nome = models.CharField("nome", max_length=60, unique=True)
    vagas = models.PositiveSmallIntegerField("vagas por dia", default=1)
    ordem = models.PositiveSmallIntegerField(
        "ordem de preenchimento", default=10,
        help_text="Funções com número menor são preenchidas primeiro na geração automática.",
    )
    sobreaviso = models.BooleanField(
        "é sobreaviso", default=False,
        help_text="Marque para a função de reserva. Ela conta meio serviço e "
        "não exige folga; seus alunos substituem quem ficar indisponível.",
    )
    ativa = models.BooleanField("ativa", default=True)

    class Meta:
        verbose_name = "função"
        verbose_name_plural = "funções"
        ordering = ["ordem", "nome"]

    def __str__(self):
        return self.nome


class Servico(models.Model):
    """Uma vaga da escala em um dia. Sem aluno = vaga em aberto."""

    data = models.DateField("data", db_index=True)
    funcao = models.ForeignKey(Funcao, on_delete=models.PROTECT, related_name="servicos")
    vaga = models.PositiveSmallIntegerField("vaga")
    aluno = models.ForeignKey(
        Aluno, on_delete=models.PROTECT, null=True, blank=True, related_name="servicos"
    )

    class Meta:
        verbose_name = "serviço escalado"
        verbose_name_plural = "serviços escalados"
        ordering = ["data", "funcao__ordem", "vaga"]
        constraints = [
            models.UniqueConstraint(fields=["data", "funcao", "vaga"], name="vaga_unica"),
            # um aluno só pode estar em uma função por dia
            models.UniqueConstraint(
                fields=["data", "aluno"], condition=models.Q(aluno__isnull=False),
                name="aluno_uma_funcao_por_dia",
            ),
        ]

    def __str__(self):
        return f"{self.data:%d/%m} · {self.funcao} {self.vaga}: {self.aluno or 'vaga em aberto'}"
