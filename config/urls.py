"""Endereços (URLs) do sistema."""

from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path

from acessos import views as acessos
from alunos import views as alunos
from core import views as core
from escalas import views as escalas
from materiais import views as materiais
from monitores import views as monitores

admin.site.site_header = "CFAP · Administração"
admin.site.site_title = "CFAP"
admin.site.index_title = "Cadastros e configurações"

urlpatterns = [
    # Login
    path("entrar/", auth_views.LoginView.as_view(), name="login"),
    path("sair/", auth_views.LogoutView.as_view(), name="logout"),
    path("senha/", acessos.TrocarSenhaView.as_view(), name="trocar_senha"),

    # Acessos e delegações
    path("acessos/", acessos.tela, name="acessos"),
    path("acessos/delegar/", acessos.delegar, name="delegar"),
    path("acessos/revogar/<int:delegacao_id>/", acessos.revogar, name="revogar"),

    # Painel do dia
    path("", core.painel, name="painel"),
    path("registro/", core.registro, name="registro"),
    path("relatorio/", core.relatorio, name="relatorio"),

    # Escala de alunos
    path("escala/", escalas.tela, name="escala"),
    path("escala/gerar/", escalas.gerar, name="escala_gerar"),
    path("escala/gerar-semana/", escalas.gerar_semana, name="escala_gerar_semana"),
    path("escala/apagar/", escalas.apagar, name="escala_apagar"),
    path("escala/vaga/", escalas.definir_vaga, name="escala_vaga"),
    path("escala/substituir/<int:servico_id>/", escalas.substituir, name="escala_substituir"),
    path("escala/folga/", escalas.ajustar_folga, name="escala_folga"),

    # Monitores
    path("monitores/", monitores.tela, name="monitores"),
    path("monitores/<int:monitor_id>/presenca/", monitores.marcar_presenca, name="monitor_presenca"),
    path("monitores/alternancia/", monitores.ajustar_alternancia, name="monitores_alternancia"),

    # Alunos e impedimentos
    path("alunos/", alunos.tela, name="alunos"),
    path("alunos/<int:aluno_id>/", alunos.ficha, name="aluno_ficha"),
    path("minha-ficha/", alunos.minha_ficha, name="minha_ficha"),
    path("alunos/impedimento/", alunos.registrar_impedimento, name="impedimento_registrar"),
    path("alunos/impedimento/<int:impedimento_id>/encerrar/", alunos.encerrar_impedimento, name="impedimento_encerrar"),

    # Cautela de material
    path("material/", materiais.tela, name="material"),
    path("material/cautelar/", materiais.cautelar, name="material_cautelar"),
    path("material/devolver/<int:cautela_id>/", materiais.devolver, name="material_devolver"),

    # Administração (cadastros)
    path("admin/", admin.site.urls),
]
