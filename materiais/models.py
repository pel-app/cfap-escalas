from django.conf import settings
from django.db import models

from alunos.models import Aluno
from monitores.models import Monitor


class TipoMaterial(models.Model):
    nome = models.CharField("nome", max_length=60, unique=True)

    class Meta:
        verbose_name = "tipo de material"
        verbose_name_plural = "tipos de material"
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class Item(models.Model):
    """Um item individual do inventário (ex.: Colete balístico CB-0001)."""

    tipo = models.ForeignKey(TipoMaterial, on_delete=models.PROTECT, related_name="itens")
    numero = models.CharField("número / série", max_length=40)
    em_uso = models.BooleanField(
        "disponível para cautela", default=True,
        help_text="Desmarque para itens em manutenção, baixados ou extraviados.",
    )
    observacao = models.CharField("observação", max_length=200, blank=True)

    class Meta:
        verbose_name = "item"
        verbose_name_plural = "itens"
        ordering = ["tipo__nome", "numero"]
        constraints = [
            models.UniqueConstraint(fields=["tipo", "numero"], name="item_unico_por_tipo"),
        ]

    def __str__(self):
        return f"{self.tipo} {self.numero}"


class Cautela(models.Model):
    """Retirada de um item por um aluno. Sem data de devolução = está com o aluno."""

    item = models.ForeignKey(Item, on_delete=models.PROTECT, related_name="cautelas")
    aluno = models.ForeignKey(Aluno, on_delete=models.PROTECT, related_name="cautelas")
    retirada = models.DateTimeField("retirada")
    entregue_por = models.ForeignKey(
        Monitor, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="+", verbose_name="entregue por",
    )
    devolucao = models.DateTimeField("devolução", null=True, blank=True)
    recebido_por = models.ForeignKey(
        Monitor, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="+", verbose_name="recebido por",
    )
    observacao = models.CharField("observação", max_length=200, blank=True)
    registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        verbose_name="registrado por",
    )

    class Meta:
        verbose_name = "cautela"
        verbose_name_plural = "cautelas"
        ordering = ["-retirada"]
        constraints = [
            # um item não pode estar com dois alunos ao mesmo tempo
            models.UniqueConstraint(
                fields=["item"], condition=models.Q(devolucao__isnull=True),
                name="item_uma_cautela_aberta",
            ),
        ]

    def __str__(self):
        return f"{self.item} com {self.aluno}"

    @property
    def aberta(self):
        return self.devolucao is None
