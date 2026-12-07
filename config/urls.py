"""Endereços (URLs) do sistema."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path

from acessos import views as acessos
from alunos import views as alunos
from core import app as app_cel
from core import views as core
from escalas import views as escalas
from materiais import views as materiais
from monitores import views as monitores
from pagina import views as pagina
from pagina import sistema_cfap
from pagina import sistema_teste, xerifes_api

admin.site.site_header = "CFAP · Administração"
admin.site.site_title = "CFAP"
admin.site.index_title = "Cadastros e configurações"

urlpatterns = [
    # App no celular/computador (Adicionar à tela inicial / Instalar)
    path("manifest.webmanifest", app_cel.manifesto, name="manifesto"),
    path("sw.js", app_cel.service_worker, name="service_worker"),
    path("offline/", app_cel.offline, name="offline"),
    # Login
    path("entrar/", auth_views.LoginView.as_view(), name="login"),
    path("sair/", auth_views.LogoutView.as_view(), name="logout"),
    path("senha/", acessos.TrocarSenhaView.as_view(), name="trocar_senha"),

    # Acessos e delegações
    path("acessos/", acessos.tela, name="acessos"),
    path("acessos/delegar/", acessos.delegar, name="delegar"),
    path("acessos/revogar/<int:delegacao_id>/", acessos.revogar, name="revogar"),

    # Página da escala (a mesma do claude.ai, guardando os dados aqui)
    path("", pagina.pagina, name="pagina"),
    path("publico/", pagina.publico, name="pagina_publico"),
    path("pagina/api/dados/", pagina.api_dados, name="pagina_api_dados"),
    path("pagina/api/gravar/", pagina.api_gravar, name="pagina_api_gravar"),
    path("pagina/api/trava/", pagina.api_trava, name="pagina_api_trava"),
    path("pagina/api/publicar/", pagina.api_publicar, name="pagina_api_publicar"),
    path("pagina/api/importar/", pagina.api_importar, name="pagina_api_importar"),
    path("sistema-cfap-teste/", sistema_teste.tela, name="sistema_teste"),
    path("api/xerifes-teste/", xerifes_api.estado, name="xerifes_estado"),
    path("api/xerifes-teste/ler/", xerifes_api.ler, name="xerifes_ler"),
    path("api/xerifes-teste/enviar/", xerifes_api.enviar, name="xerifes_enviar"),
    path("api/xerifes-teste/apagar/", xerifes_api.apagar, name="xerifes_apagar"),
    path("api/sistema-cfap/alteracoes/", sistema_cfap.receber_alteracoes, name="sistema_cfap_alteracoes"),

    # Painel do dia (sistema completo: monitores, material, relatórios)
    path("painel/", core.painel, name="painel"),
    path("registro/", core.registro, name="registro"),
    path("relatorio/", core.relatorio, name="relatorio"),
    path("importar/", core.importar, name="importar"),

    # Escala de alunos
    path("escala/", escalas.tela, name="escala"),
    path("escala/documento/", escalas.documento, name="escala_documento"),
    path("escala/excel/", escalas.documento_xlsx, name="escala_xlsx"),
    path("escala/pdf/", escalas.documento_pdf, name="escala_pdf"),
    path("escala/gerar-documento/", escalas.gerar_documento, name="escala_gerar_documento"),
    path("escala/gerar/", escalas.gerar, name="escala_gerar"),
    path("escala/gerar-semana/", escalas.gerar_semana, name="escala_gerar_semana"),
    path("escala/apagar/", escalas.apagar, name="escala_apagar"),
    path("escala/publicar/", escalas.publicar, name="escala_publicar"),
    path("escala/cabecalho/", escalas.cabecalho, name="escala_cabecalho"),
    path("escala/vaga/<int:servico_id>/", escalas.definir_vaga, name="escala_vaga"),
    path("escala/manutencao/<int:manutencao_id>/", escalas.definir_manutencao, name="escala_manutencao"),
    path("escala/substituir/<int:servico_id>/", escalas.substituir, name="escala_substituir"),
    path("escala/trocar/<int:servico_id>/", escalas.trocar, name="escala_trocar"),
    path("escala/documento/editar/", escalas.editar_documento, name="escala_editar_documento"),
    path("escala/documento/editor/", escalas.editor_visual, name="escala_editor"),
    path("escala/vaga/<int:servico_id>/candidatos/", escalas.vaga_candidatos, name="escala_vaga_candidatos"),
    path("escala/vaga/<int:servico_id>/definir/", escalas.vaga_definir_json, name="escala_vaga_json"),
    path("escala/folga/", escalas.ajustar_folga, name="escala_folga"),
    path("escala/automatico/", escalas.ajustar_automatico, name="escala_automatico"),

    # Monitores
    path("monitores/", monitores.tela, name="monitores"),
    path("monitores/<int:monitor_id>/presenca/", monitores.marcar_presenca, name="monitor_presenca"),
    path("monitores/grades/", monitores.ajustar_grades, name="monitores_grades"),
    path("monitores/permuta/", monitores.registrar_permuta, name="permuta_registrar"),
    path("monitores/permuta/<int:permuta_id>/desfazer/", monitores.desfazer_permuta, name="permuta_desfazer"),
    path("monitores/<int:monitor_id>/grade/", monitores.mudar_grade, name="monitor_grade"),

    # Alunos e impedimentos
    path("alunos/", alunos.tela, name="alunos"),
    path("alunos/<int:aluno_id>/", alunos.ficha, name="aluno_ficha"),
    path("minha-ficha/", alunos.minha_ficha, name="minha_ficha"),
    path("alunos/cadastrar/", alunos.cadastrar, name="aluno_cadastrar"),
    path("alunos/<int:aluno_id>/editar/", alunos.editar, name="aluno_editar"),
    path("alunos/impedimento/", alunos.registrar_impedimento, name="impedimento_registrar"),
    path("alunos/impedimento/<int:impedimento_id>/encerrar/", alunos.encerrar_impedimento, name="impedimento_encerrar"),
    path("alunos/impedimento/<int:impedimento_id>/voltou/", alunos.voltou_hoje, name="impedimento_voltou"),
    path("alunos/alteracoes/lista/", alunos.alteracoes_lista, name="alteracoes_lista"),

    # Cautela de material
    path("material/", materiais.tela, name="material"),
    path("material/cautelar/", materiais.cautelar, name="material_cautelar"),
    path("material/devolver/<int:cautela_id>/", materiais.devolver, name="material_devolver"),

    # Administração (cadastros)
    path("admin/", admin.site.urls),
]

if settings.DEBUG:  # em produção, o servidor web entrega os arquivos enviados
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
