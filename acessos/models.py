from django.conf import settings
from django.db import models
from django.utils import timezone


class Acesso(models.Model):
    """Liga um usuário do sistema à pessoa que ele é (monitor ou aluno)."""

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="acesso", verbose_name="usuário"
    )
    monitor = models.OneToOneField(
        "monitores.Monitor", on_delete=models.SET_NULL, null=True, blank=True, related_name="acesso"
    )
    aluno = models.OneToOneField(
        "alunos.Aluno", on_delete=models.SET_NULL, null=True, blank=True, related_name="acesso"
    )
    deve_trocar_senha = models.BooleanField(
        "deve trocar a senha no próximo acesso", default=True,
        help_text="Marcado quando a senha é provisória.",
    )

    class Meta:
        verbose_name = "vínculo de acesso"
        verbose_name_plural = "vínculos de acesso"

    def __str__(self):
        return f"{self.usuario.username} → {self.monitor or self.aluno or 'sem vínculo'}"


class DelegacaoQuerySet(models.QuerySet):
    def ativas(self, momento=None):
        agora = momento or timezone.now()
        return self.filter(revogada_em__isnull=True, inicio__lte=agora, fim__gt=agora)


class Delegacao(models.Model):
    """Permissão temporária que um monitor (ou o administrador) dá a um aluno.
    Vale do início ao fim indicados, ou até ser revogada."""

    delegante = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="delegacoes_dadas", verbose_name="delegado por"
    )
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="delegacoes_recebidas", verbose_name="aluno"
    )
    acoes = models.JSONField("ações permitidas", default=list)
    funcao = models.CharField(
        "motivo / função", max_length=120,
        help_text="Ex.: Aluno de Dia, auxiliar da reserva.",
    )
    inicio = models.DateTimeField("início", default=timezone.now)
    fim = models.DateTimeField("término")
    revogada_em = models.DateTimeField("revogada em", null=True, blank=True)
    revogada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="+", verbose_name="revogada por",
    )
    criada_em = models.DateTimeField("criada em", auto_now_add=True)

    objects = DelegacaoQuerySet.as_manager()

    class Meta:
        verbose_name = "delegação"
        verbose_name_plural = "delegações"
        ordering = ["-inicio"]

    def __str__(self):
        return f"{nome_usuario(self.usuario)} · {self.funcao} (delegado por {nome_usuario(self.delegante)})"

    @property
    def situacao(self):
        agora = timezone.now()
        if self.revogada_em:
            return "revogada"
        if self.fim <= agora:
            return "encerrada"
        if self.inicio > agora:
            return "programada"
        return "ativa"


def nome_usuario(user):
    """Nome para exibir: o cadastro vinculado (ex.: 'Cb PM Barros', 'Al 101 Ribeiro') ou o nome do usuário."""
    if user is None:
        return "sistema"
    acesso = getattr(user, "acesso", None) if hasattr(user, "acesso") else None
    if acesso:
        if acesso.monitor_id:
            return str(acesso.monitor)
        if acesso.aluno_id:
            return str(acesso.aluno)
    return user.get_full_name() or user.username
