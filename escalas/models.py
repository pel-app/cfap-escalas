"""
Estrutura da "Escala de Expediente e Serviço Interno".

- ModeloEscala ... o "estilo" da escala (Dia útil, Sábado, Domingo/feriado):
                   quais funções entram, horários, textos de atribuições.
- Funcao ......... cada linha da escala (Aluno de Dia, Balizador, Hasteamento...)
                   e como os alunos são escolhidos.
- EscalaDia ...... a escala de uma data: modelo usado, Oficial de Dia, Adjunto, situação.
- Servico ........ um aluno numa vaga (titular ou sobreaviso).
- LocalManutencao / Manutencao ... pelotões designados para a manutenção do CFAP.
- Feriado ........ datas que usam o modelo de feriado.
"""

from django.conf import settings
from django.db import models

from alunos.models import Aluno, Companhia, Pelotao

DIAS_SEMANA = [(0, "Segunda"), (1, "Terça"), (2, "Quarta"), (3, "Quinta"), (4, "Sexta"), (5, "Sábado"), (6, "Domingo")]


class Funcao(models.Model):
    SECOES = [
        ("cabecalho", "Cabeçalho (ex.: Auxiliar ao Oficial de Dia)"),
        ("balizamento", "Balizamento"),
        ("aluno_de_dia", "Aluno de Dia das companhias"),
        ("missao", "Missões"),
    ]

    nome = models.CharField("nome", max_length=80, unique=True)
    nome_documento = models.CharField(
        "nome no documento", max_length=80, blank=True,
        help_text="Como sai impresso. Em branco = o nome em maiúsculas.",
    )
    secao = models.CharField("seção do documento", max_length=20, choices=SECOES)
    por_companhia = models.BooleanField(
        "uma por companhia", default=False,
        help_text="Marque para o Aluno de Dia: cada companhia tem o seu, escolhido entre os alunos dela.",
    )
    vagas = models.PositiveSmallIntegerField(
        "alunos por dia", default=1, help_text="Se for por companhia, é a quantidade em cada companhia."
    )
    tem_sobreaviso = models.BooleanField(
        "tem sobreaviso", default=False,
        help_text="Cada vaga tem um sobreaviso. O sobreaviso de hoje é o titular de amanhã.",
    )
    mesmo_pelotao = models.BooleanField(
        "alunos do mesmo pelotão", default=False,
        help_text="Todos os alunos da função vêm do mesmo pelotão, em números seguidos (balizadores, duplas das missões).",
    )
    REPETICAO = [
        ("ciclo", "Não repetir até todos do grupo cumprirem (ciclo)"),
        ("uma_vez", "Uma vez só (não repete nunca)"),
        ("livre", "Pode repetir (só respeita a folga)"),
    ]
    ORDENS = [
        ("numerica", "Ordem numérica: 601, depois 602, 603…"),
        ("pelotao", "Um pelotão por dia (6º, 7º, 8º…)"),
    ]
    ordem_rodizio = models.CharField(
        "ordem do rodízio", max_length=10, choices=ORDENS, default="numerica",
        help_text="Numérica: a escala segue a ordem dos números dos alunos, continuando de onde parou.",
    )
    SENTIDOS = [
        ("crescente", "Do menor número para o maior (do mais antigo para o mais moderno)"),
        ("decrescente", "Do maior número para o menor (do mais moderno para o mais antigo)"),
    ]
    sentido = models.CharField(
        "ordem dentro do pelotão", max_length=12, choices=SENTIDOS, default="crescente",
        help_text="No rodízio “um pelotão por dia”: por onde começa dentro de cada pelotão. "
        "Ex.: Aluno de Dia do 21º = 2101, 2102…; Auxiliar = do mais moderno, 2140, 2139…",
    )
    repeticao = models.CharField(
        "repetição", max_length=10, choices=REPETICAO, default="ciclo",
        help_text="Ciclo: quem já cumpriu esta função só volta a ela depois que todos os alunos "
        "do grupo (a companhia, no Aluno de Dia; todo o efetivo, nas demais) também cumprirem.",
    )
    grupo_repeticao = models.CharField(
        "contar junto com", max_length=60, blank=True,
        help_text="Funções com o mesmo nome aqui contam juntas. Ex.: escreva “Missões do pavilhão” no "
        "Hasteamento e na Dobra: quem fez uma não faz a outra no mesmo ciclo.",
    )
    horario = models.CharField("horário padrão", max_length=80, blank=True)
    ordem = models.PositiveSmallIntegerField("ordem", default=10)
    ativa = models.BooleanField("ativa", default=True)

    class Meta:
        verbose_name = "função"
        verbose_name_plural = "funções"
        ordering = ["ordem", "nome"]

    def __str__(self):
        return self.nome

    @property
    def nome_impresso(self):
        return self.nome_documento or self.nome.upper()


class ModeloEscala(models.Model):
    nome = models.CharField("nome", max_length=60, unique=True, help_text="Ex.: Dia útil, Sábado, Domingo e feriado")
    dias_semana = models.CharField(
        "dias da semana", max_length=20, blank=True,
        help_text="Números separados por vírgula: 0=segunda … 5=sábado, 6=domingo. Ex.: 0,1,2,3,4",
    )
    usar_em_feriados = models.BooleanField("usar em feriados", default=False)
    linhas_turma = models.TextField(
        "linhas da turma", blank=True,
        help_text="Uma por linha, no formato  TURMA | PELOTÕES | HORÁRIO.  Ex.: CFP 2026/2027 | 6º AO 30º PELOTÕES | 06H45MIN ÀS 19H00 (CFAP). "
        "Use {D} para o número do dispositivo do dia e {LD} para o local dele (a linha some quando o dia não tem dispositivo).",
    )
    incluir_manutencao = models.BooleanField("incluir manutenção do CFAP", default=False)
    sufixo_companhia = models.CharField(
        "texto depois da companhia", max_length=20, blank=True,
        help_text="Ex.: “ CFP” no domingo, para sair “ALUNO DE DIA DA 2ª CIA CFP”.",
    )
    textos = models.ManyToManyField("TextoAtribuicao", blank=True, verbose_name="atribuições e observações impressas")

    class Meta:
        verbose_name = "modelo de escala"
        verbose_name_plural = "modelos de escala"
        ordering = ["nome"]

    def __str__(self):
        return self.nome

    @property
    def dias(self):
        return {int(x) for x in self.dias_semana.split(",") if x.strip().isdigit()}

    def linhas(self):
        out = []
        for linha in self.linhas_turma.splitlines():
            partes = [p.strip() for p in linha.split("|")]
            if any(partes):
                out.append((partes + ["", "", ""])[:3])
        return out


class ItemModelo(models.Model):
    """Função que entra num modelo, com horário próprio se for diferente."""

    modelo = models.ForeignKey(ModeloEscala, on_delete=models.CASCADE, related_name="itens")
    funcao = models.ForeignKey(Funcao, on_delete=models.CASCADE, related_name="+")
    horario = models.CharField("horário neste modelo", max_length=80, blank=True, help_text="Em branco = horário padrão da função.")
    local = models.CharField("local", max_length=80, blank=True)

    class Meta:
        verbose_name = "função do modelo"
        verbose_name_plural = "funções do modelo"
        ordering = ["funcao__ordem"]
        constraints = [models.UniqueConstraint(fields=["modelo", "funcao"], name="funcao_unica_no_modelo")]

    def __str__(self):
        return f"{self.modelo} · {self.funcao}"

    @property
    def horario_final(self):
        return self.horario or self.funcao.horario


class TextoAtribuicao(models.Model):
    titulo = models.CharField("título", max_length=120, help_text="Ex.: PRINCIPAIS ATRIBUIÇÕES ALUNO DE DIA À CIA")
    texto = models.TextField("texto", help_text="Um item por linha.")
    destaque = models.BooleanField("destacar (observação em amarelo)", default=False)
    ordem = models.PositiveSmallIntegerField("ordem", default=10)

    class Meta:
        verbose_name = "texto de atribuições"
        verbose_name_plural = "textos de atribuições"
        ordering = ["ordem"]

    def __str__(self):
        return self.titulo

    def itens(self):
        return [l.strip() for l in self.texto.splitlines() if l.strip()]


class Feriado(models.Model):
    data = models.DateField("data", unique=True)
    nome = models.CharField("nome", max_length=80)

    class Meta:
        verbose_name = "feriado"
        verbose_name_plural = "feriados"
        ordering = ["data"]

    def __str__(self):
        return f"{self.data:%d/%m/%Y} · {self.nome}"


class EscalaDia(models.Model):
    SITUACOES = [("rascunho", "Rascunho"), ("publicada", "Publicada")]

    data = models.DateField("data", unique=True)
    modelo = models.ForeignKey(ModeloEscala, on_delete=models.PROTECT, related_name="+")
    oficial_dia = models.CharField("Oficial de Dia", max_length=80, blank=True)
    adjunto = models.CharField("Adjunto ao Oficial de Dia", max_length=80, blank=True)
    observacao = models.CharField("observação", max_length=200, blank=True)
    dispositivo = models.PositiveSmallIntegerField(
        "dispositivo de organização da tropa", null=True, blank=True,
        help_text="Gravado quando a escala é gerada (rodízio em Configuração). Vai no lugar de {D} nas linhas da turma.",
    )
    ajustes = models.JSONField(
        "ajustes do documento", default=dict, blank=True,
        help_text="Mudanças feitas à mão só nesta escala: título, linhas da turma, horários, nomes das funções, textos.",
    )
    situacao = models.CharField("situação", max_length=10, choices=SITUACOES, default="rascunho")
    publicada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    publicada_em = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "escala do dia"
        verbose_name_plural = "escalas do dia"
        ordering = ["-data"]

    def __str__(self):
        return f"Escala de {self.data:%d/%m/%Y}"


class Servico(models.Model):
    """Uma vaga da escala num dia. Sem aluno = vaga em aberto."""

    TIPOS = [("titular", "Titular"), ("sobreaviso", "Sobreaviso")]

    data = models.DateField("data", db_index=True)
    funcao = models.ForeignKey(Funcao, on_delete=models.PROTECT, related_name="servicos")
    companhia = models.ForeignKey(Companhia, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    vaga = models.PositiveSmallIntegerField("vaga")
    tipo = models.CharField("tipo", max_length=10, choices=TIPOS, default="titular")
    aluno = models.ForeignKey(Aluno, on_delete=models.PROTECT, null=True, blank=True, related_name="servicos")
    # entrou na frente para cumprir o serviço que perdeu por estar com alteração (não mexe no rodízio do pelotão)
    perdeu_vez = models.BooleanField("cumpre o que perdeu", default=False)

    class Meta:
        verbose_name = "serviço escalado"
        verbose_name_plural = "serviços escalados"
        ordering = ["data", "funcao__ordem", "companhia__ordem", "vaga", "tipo"]
        constraints = [
            models.UniqueConstraint(fields=["data", "funcao", "companhia", "vaga", "tipo"], name="vaga_unica"),
            models.UniqueConstraint(
                fields=["data", "aluno"], condition=models.Q(aluno__isnull=False),
                name="aluno_uma_funcao_por_dia",
            ),
        ]

    def __str__(self):
        cia = f" {self.companhia}" if self.companhia_id else ""
        return f"{self.data:%d/%m} · {self.funcao}{cia} {self.vaga} ({self.get_tipo_display()}): {self.aluno or 'vaga em aberto'}"

    @property
    def e_sobreaviso(self):
        return self.tipo == "sobreaviso"


class LocalManutencao(models.Model):
    nome = models.CharField("local", max_length=60, unique=True, help_text="Ex.: Refeitório, Anexo I")
    pelotoes_por_dia = models.PositiveSmallIntegerField("pelotões por dia", default=1)
    ordem = models.PositiveSmallIntegerField("ordem", default=10)
    ativo = models.BooleanField("ativo", default=True)

    class Meta:
        verbose_name = "local de manutenção"
        verbose_name_plural = "locais de manutenção"
        ordering = ["ordem"]

    def __str__(self):
        return self.nome


class Manutencao(models.Model):
    data = models.DateField("data", db_index=True)
    local = models.ForeignKey(LocalManutencao, on_delete=models.PROTECT, null=True, blank=True)
    local_texto = models.CharField("local (escrito à mão)", max_length=80, blank=True)
    posicao = models.PositiveSmallIntegerField(default=1)
    pelotao = models.ForeignKey(Pelotao, on_delete=models.PROTECT, null=True, blank=True)

    class Meta:
        verbose_name = "manutenção"
        verbose_name_plural = "manutenção"
        ordering = ["data", "local__ordem", "posicao"]
        constraints = [models.UniqueConstraint(fields=["data", "local", "posicao"], name="manutencao_unica")]

    def __str__(self):
        return f"{self.data:%d/%m} · {self.nome_local}: {self.pelotao or '—'}"

    @property
    def nome_local(self):
        return self.local_texto or (self.local.nome if self.local_id else "")


class SecaoGuardada(models.Model):
    """Seção extra guardada para reaproveitar em outros dias (ex.: “Instrução de tiro - estande”).
    Os dados têm o mesmo formato de EscalaDia.ajustes["blocos"][n]."""

    nome = models.CharField("nome", max_length=120, unique=True)
    dados = models.JSONField("conteúdo", default=dict)
    atualizada_em = models.DateTimeField("atualizada em", auto_now=True)

    class Meta:
        verbose_name = "seção guardada"
        verbose_name_plural = "seções guardadas"
        ordering = ["nome"]

    def __str__(self):
        return self.nome
