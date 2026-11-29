from django.conf import settings
from django.db import models


class Configuracao(models.Model):
    """Parâmetros gerais do sistema. Existe um único registro (id=1),
    editável em Administração > Configuração."""

    ESTILOS_GRADE = [
        (2, "24x24 · 2 grades (A e B alternando)"),
        (3, "24x48 · 3 grades (A, B e C)"),
        (4, "24x72 · 4 grades (A, B, C e D)"),
    ]

    # --- Grades dos monitores ---
    estilo_grade = models.PositiveSmallIntegerField(
        "estilo da escala dos monitores", choices=ESTILOS_GRADE, default=2,
        help_text="As grades se revezam a cada dia nesta ordem. Monitores da grade "
        "“Expediente” trabalham de segunda a sexta, exceto feriados.",
    )
    data_referencia_grade_a = models.DateField(
        "Dia em que a Grade A está de serviço",
        help_text="Qualquer dia em que a Grade A trabalhou ou vai trabalhar. "
        "As grades se revezam a cada dia a partir dele.",
    )

    # --- Documento da escala de alunos ---
    cabecalho = models.TextField(
        "cabeçalho do documento",
        default="SECRETARIA DE ESTADO DE SEGURANÇA PÚBLICA E DEFESA SOCIAL\nPOLICIA MILITAR DO PARÁ\n"
        "DEPARTAMENTO GERAL DE EDUCAÇÃO E CULTURA\nCENTRO DE FORMAÇÃO E APERFEIÇOAMENTO DE PRAÇAS \"CEL MOREIRA\"",
        help_text="Uma linha por linha impressa. A última sai em negrito.",
    )
    brasao_esquerdo = models.ImageField(
        "brasão da esquerda", upload_to="brasoes/", blank=True,
        help_text="Imagem PNG ou JPG (ex.: brasão do Estado). Aparece no documento e no Excel.",
    )
    brasao_direito = models.ImageField(
        "brasão da direita", upload_to="brasoes/", blank=True, help_text="Ex.: brasão da PMPA.",
    )
    titulo_documento = models.CharField("título do documento", max_length=120, default="ESCALA DE EXPEDIENTE E SERVIÇO INTERNO CFP")
    escalante = models.CharField("escalante", max_length=80, blank=True, help_text="Ex.: SD PM FULANO")
    assinante_nome = models.CharField("quem assina", max_length=120, blank=True, help_text="Nome completo, posto e RG")
    assinante_cargo = models.CharField("cargo de quem assina", max_length=120, default="Chefe do Corpo de Alunos - CFAP")
    folga_minima = models.PositiveSmallIntegerField(
        "Folga mínima entre serviços (dias)",
        default=2,
        help_text="Dias que o aluno deve folgar antes e depois de um serviço.",
    )
    # --- Geração automática da escala de alunos ---
    gerar_automaticamente = models.BooleanField(
        "gerar a escala automaticamente", default=True,
        help_text="O sistema mantém sempre gerados os próximos dias. Dias já gerados nunca são alterados.",
    )
    dias_antecedencia = models.PositiveSmallIntegerField(
        "gerar com quantos dias de antecedência", default=3,
        help_text="Ex.: 3 = hoje e os 3 dias seguintes ficam sempre prontos.",
    )
    publicar_automaticamente = models.BooleanField(
        "publicar automaticamente", default=False,
        help_text="Se marcado, a escala gerada sem nenhum problema já sai publicada. "
        "Se desmarcado, fica como rascunho até o escalante conferir e publicar.",
    )
    inicio_contagem = models.DateField(
        "contar serviços a partir de", null=True, blank=True,
        help_text="Início do curso/turma. Serviços anteriores não contam para o ciclo de funções. Em branco = todos.",
    )
    ultima_geracao_automatica = models.DateTimeField(null=True, blank=True, editable=False)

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
