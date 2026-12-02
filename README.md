# Sistema de Escalas do CFAP

Sistema web para o controle diário do CFAP:

- **Painel do dia:** grade de serviço, presença dos monitores, escala de alunos, alertas e o registro de alterações. A tela se atualiza sozinha a cada 60 segundos.
- **Escala de alunos:** é gerada automaticamente e respeita os impedimentos, a folga mínima e o rodízio. Também pode ser editada à mão, com os alunos impedidos bloqueados.
- **Monitores (Grades A/B):** presença diária (presente, atraso, falta, dispensado) e frequência do mês.
- **Alunos e impedimentos:** dispensa médica, licença, férias e missão, com início e término.
- **Cautela de material:** coletes, tonfas, algemas, rádios etc., com quem retirou, quem entregou e a devolução.
- **Registro de alterações:** tudo o que muda fica gravado com data, hora e usuário.

Feito em **Python 3.12+** com **Django 5.2 LTS**. Não há framework de JavaScript nem etapa de compilação.

---

## Usar em qualquer celular e computador (online, grátis, sem o Claude)

Siga **[COLOCAR-ONLINE.md](COLOCAR-ONLINE.md)**: o sistema fica num endereço próprio (PythonAnywhere, plano gratuito),
abre em Android, iPhone e computador e pode ser instalado como app na tela inicial. Os dados da página do claude.ai
são trazidos em **Importar › Dados da página online**.

## Instalar num computador (sem programação, grátis)

1. Instale o **Python** (gratuito): https://www.python.org/downloads/ — no Windows, **marque "Add python.exe to PATH"**.
2. No GitHub do projeto, clique em **Code → Download ZIP** e extraia a pasta (botão direito → Extrair tudo).
3. Dentro da pasta, dê dois cliques em **INSTALAR-WINDOWS.bat** (no Mac: **INSTALAR-MAC.command**).
   Responda **S** para ver com dados de exemplo (usuário `cabo`, senha `demo-cfap-2026`) ou **N** para criar seu usuário.
4. Para usar, dê dois cliques em **ABRIR-SISTEMA-WINDOWS.bat** (Mac: **ABRIR-SISTEMA-MAC.command**). O navegador abre
   sozinho. Deixe a janela preta aberta enquanto usa. Celulares no mesmo Wi-Fi abrem pelo endereço que aparece nela.

Internet só é necessária na instalação. Depois funciona sem internet e sem o Claude.
Se o Windows perguntar sobre o Firewall, permita em "redes privadas" (para os celulares acessarem).

## Como rodar no seu computador (para quem programa)

```bash
# 1. Criar o ambiente virtual e instalar o Django
python -m venv .venv
source .venv/bin/activate          # no Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 2. Criar o banco de dados
python manage.py migrate
python manage.py configurar_inicial   # cria funções da escala, tipos de material e perfis de acesso

#    (companhias 2ª a 6ª CIA com os pelotões 6 a 30, funções, modelos de escala,
#     locais de manutenção e textos de atribuições — tudo editável em Cadastros)

# 3. (Opcional) Carregar dados FICTÍCIOS para testar
python manage.py carregar_exemplo     # atenção: apaga alunos, monitores, escalas e cautelas
#    cria os usuários capitao, cabo, monitor e reserva (senha: demo-cfap-2026)

# 4. Criar seu usuário de acesso
python manage.py createsuperuser

# 5. Iniciar
python manage.py runserver
```

Abra http://127.0.0.1:8000 e entre com o usuário criado.

Para rodar os testes automáticos: `python manage.py test`

---

## Acesso ao sistema

**Cada pessoa tem o próprio usuário.** Nunca compartilhe senha: tudo o que é feito com um usuário fica registrado em nome dele.

| Perfil | Quem | Pode |
|---|---|---|
| **Comando** | Capitão e oficiais | Ver tudo. **Não altera nada.** |
| **Administrador** | Cabo designado e um substituto | Tudo: cadastros, usuários, gerar escala, configurações. Não consegue se tornar superusuário. |
| **Monitor** | Monitores das grades A e B | Presença, impedimentos, ajustes e substituições na escala, cautela. **Pode delegar tarefas a alunos.** |
| **Reserva de material** | Responsável pela reserva | Cautela e devolução. |
| **Aluno** | Alunos | Só vê a própria ficha. Só faz algo se receber uma **delegação**. |

### Delegação (monitor → aluno)

Na tela **Acessos**, o monitor escolhe:
- o aluno (os escalados do dia aparecem primeiro);
- o motivo (por exemplo, "Aluno de Dia");
- as tarefas;
- até quando a delegação vale (padrão: 08h do dia seguinte, máximo de 72 horas).

- Só podem ser delegados o registro de material, o de impedimentos e os ajustes na escala. **Nunca** podem ser delegados: gerar escala, presença dos monitores, cadastros e configurações.
- Ninguém delega o que não pode fazer.
- A delegação termina sozinha no horário marcado. Antes disso, quem delegou ou o administrador pode revogá-la.
- O que o aluno fizer aparece no Registro como "… por delegação de Cb PM Fulano".
- O Comando vê as delegações ativas no Painel e na tela Acessos.

### Como criar os acessos (administrador)

1. Em **Cadastros › Alunos** (ou **Monitores**), selecione as pessoas e use a ação **"Criar acesso ao sistema"**.
2. O sistema cria os usuários com senha provisória: `al101` para o aluno nº 101, e a matrícula para os monitores.
3. Entregue as senhas pessoalmente. No primeiro acesso a pessoa **é obrigada a trocar a senha**.
4. Para o Comando, a Reserva e outro Administrador: em **Cadastros › Usuários**, crie o usuário e escolha o perfil em "Grupos".
5. Se alguém esquecer a senha: **Cadastros › Usuários** → selecione a pessoa → **"Gerar senha provisória"**.
6. Se alguém sair do CFAP: desmarque **"Ativo"** no usuário. Não exclua, para não perder o histórico.

A sessão expira em 12 horas ou quando o navegador é fechado. As regras ficam em `core/permissoes.py`.

## A escala de alunos (Escala de Expediente e Serviço Interno)

O sistema gera, todos os dias, a escala no mesmo formato do documento oficial do CFAP:
Oficial de Dia, Adjunto, Auxiliar ao Oficial de Dia, Balizadores, Aluno de Dia de cada companhia
com sobreaviso, Missões (pavilhão e cerimonial), Manutenção do CFAP, atribuições, escalante e assinatura.

**Como a geração funciona** (regras em `escalas/regras.py`):
1. O **modelo** do dia define o que entra: *Dia útil*, *Sábado* ou *Domingo e feriado* (reduzido).
2. **O sobreaviso de hoje é o titular de amanhã** (Aluno de Dia e Auxiliar ao Oficial de Dia). Se ele ficar impedido, entra o próximo do rodízio.
3. **Aluno de Dia — um pelotão por dia em cada companhia** (5ª CIA: 21º → 22º → 23º → 24º → 25º → 21º…), dentro do
   pelotão do menor número para o maior, continuando de onde parou (2101, 2201, 2301, 2401, 2501, 2102…).
   **Auxiliar ao Oficial de Dia — um pelotão por dia, todos os pelotões das 5 companhias**, pegando o mais moderno
   (maior número) de cada pelotão. Configurável por função em Cadastros › Funções ("ordem do rodízio" e "ordem
   dentro do pelotão"). Balizadores e missões seguem a ordem numérica.
   Quem está impedido ou tirou serviço na véspera é pulado e entra no dia seguinte. Cada função geral (Auxiliar, Balizadores, Missões) começa a fila num ponto diferente do efetivo, para não disputar os mesmos alunos.
   Por função dá para trocar para "um pelotão por dia" (Cadastros › Funções).
4. **Dispositivo de organização da tropa** (dias úteis): rodízio descendo 3 → 2 → 1 (padrão, igual às escalas
   assinadas: 30/11/2026 = 3, 01/12 = 2, 02/12 = 1); também subindo, fixo por dia da semana ou não usar
   (Configuração). Sai em destaque vermelho sobre amarelo na linha do HORÁRIO; o número fica gravado na escala
   quando ela é gerada e não é copiado para os dias seguintes.
5. **Balizadores e duplas das missões** saem de um mesmo pelotão, em números seguidos.
6. **Manutenção:** os pelotões se revezam pelos locais.
6. Quem tem **alteração** (DM, fora do CFAP, licença, férias, missão, baixa, luto/núpcias) **não é escalado do início ao último dia, inclusive**; volta no dia seguinte ao término. Se a alteração chegar depois da escala pronta, o sistema avisa e o botão **Substituir** resolve (entra o sobreaviso).
   **Uma função por dia** para cada aluno.
7. A escala só pode ser **publicada** sem alunos indisponíveis e sem vagas em aberto.

8. **Não repetição:** no **Aluno de Dia** e no **Auxiliar ao Oficial de Dia**, quem já foi escalado não é escalado de novo até todos do grupo cumprirem.
   **A escolha manual libera:** se o escalante digitar um aluno que já cumpriu, o sistema aceita, avisa e registra "repetição autorizada manualmente".
   Em cada função, quem já cumpriu só volta a ela depois que **todos do grupo** cumprirem.
   O grupo é a companhia, no Aluno de Dia, e todo o efetivo, nas demais funções. Hasteamento e Dobra do Pavilhão contam juntas.
   Cada função pode ser configurada como *ciclo*, *uma vez só* ou *livre*, e pode ser agrupada com outras ("contar junto com").
   A tela Escala mostra o **andamento do ciclo** de cada função.

### Geração automática todos os dias

A escala é gerada sozinha: **hoje e os próximos dias** (3 por padrão) ficam sempre prontos.
Dias já gerados **nunca** são alterados pela geração automática. A configuração fica na tela Escala › Geração automática:
- ligar ou desligar a geração;
- escolher quantos dias de antecedência;
- **publicar sozinha** quando a escala não tiver nenhum problema. Se desligado, fica como rascunho e aparece no Painel como "Conferir".

Ela roda de duas formas:
1. **Tarefa agendada no servidor (recomendado), todo dia às 00h05:**
   - Linux (cron): `5 0 * * * cd /caminho/cfap-sistema && .venv/bin/python manage.py gerar_escalas_automaticas`
   - Windows (Agendador de Tarefas): ação `C:\caminho\cfap-sistema\.venv\Scripts\python.exe manage.py gerar_escalas_automaticas`, com "Iniciar em" apontando para a pasta do sistema.
2. **Garantia extra:** mesmo sem a tarefa agendada, ao abrir o Painel ou a Escala o sistema confere (no máximo a cada 10 minutos) e gera o que faltar.

**Rotina sugerida:** o escalante lança as alterações do dia, confere a escala, preenche Oficial de Dia e Adjunto,
publica e clica em **Baixar PDF**. O PDF é assinado no gov.br, como hoje.

**O número do aluno indica o pelotão** (1018 = 10º pelotão, aluno 18). Na importação, o pelotão é deduzido do número.

**Estilos da escala** (Cadastros › Escalas): crie ou edite modelos, escolha os dias da semana, as funções, os horários,
o local dos balizadores, os textos de atribuições e os feriados. O cabeçalho, o escalante e quem assina ficam em
Cadastros › Configuração.

## Grades dos monitores

- **Estilos:** 24x24 (A/B), 24x48 (A/B/C) ou 24x72 (A/B/C/D). Escolha na tela Monitores.
- **Expediente (grade E):** trabalha de segunda a sexta, exceto feriados.
- **Permutas:** registre quem sai e quem entra. A presença do dia já considera a troca.
- **Calendário do mês:** mostra a grade de serviço de cada dia.
- **Importação:** cadastre todos os monitores e suas grades por planilha (tela **Importar**).

## Cadastrar alunos

Três formas (só o administrador):
1. **Por documento:** na tela **Importar**, envie um **PDF, Word (.doc ou .docx), LibreOffice (.odt) ou texto**, ou cole a lista.
   - O sistema encontra os alunos no formato `AL SD PM 1018 YONE` (ou `1018 YONE`, um por linha). Isso vale para boletins, relações da turma e escalas já publicadas.
   - Ele mostra uma **prévia** para conferir, corrigir nomes e desmarcar antes de salvar. O pelotão vem do número.
   - PDF escaneado (foto do papel) não tem texto: use a planilha ou cole a lista.
2. **Por planilha** (.xlsx/.csv), também na tela Importar. Há planilhas-modelo para baixar.
3. **Manual:** um por vez, na tela **Alunos › Cadastrar aluno**. Para corrigir ou desligar, use a ficha do aluno › **Editar dados**.

## Alterações dos alunos (DM, fora do CFAP…)

Tela **Alunos**:
- **Lançar alteração:** número do aluno, tipo, detalhe (opcional, sem diagnóstico/CID), início e **término ou "quantos dias"**
  (início 01/12 + 3 dias = até 03/12, volta em 04/12).
- **Colar lista:** cole várias de uma vez, uma por linha (`1018 DM até 02/12`, `1205 fora do CFAP 01/12 a 05/12`,
  `705 licença 3 dias`). O sistema mostra a prévia para conferir antes de registrar.
- **Indisponíveis em dd/mm** com "pode ser escalado a partir de"; **Voltou em dd/mm** encerra a alteração antes do previsto;
  **Apagar** remove uma alteração lançada por engano. Tudo fica no Registro.

## Gerar a escala e enviar no grupo

Na tela **Escala**, escolha o dia:
- **Gerar e baixar PDF:** gera a escala e já baixa o documento, sem precisar conferir nada.
- **Gerar e conferir antes:** gera e mostra a escala para revisar.

Na escala gerada:
- **Trocar** (em cada vaga): mostra os próximos da fila do rodízio, ou busca por número/nome, cada um com a situação:
  verde = disponível; amarelo = pode, com atenção (sem folga, já cumpriu a função → fica como *escolha manual*);
  vermelho = não pode, com o motivo (ex.: "DM até 29/11 (pode a partir de 30/11)", "já escalado hoje", "é da 3ª CIA").
- **Editar documento:** muda à mão, **só naquele dia**, título, linhas da turma, horários, nomes das funções,
  manutenção (local/pelotão, incluir/apagar linhas) e atribuições/observações. **Voltar ao padrão** desfaz.
- **Aba "Documento"** (no menu, ao lado de "Escala"): a escala do dia aparece como a folha A4 do PDF, editável ali
  mesmo, sem precisar do Excel. Clique e **comece a digitar**; dois cliques, Enter ou F2 corrigem; setas e Tab
  andam entre as células; Delete apaga; Ctrl+Z desfaz; **salva sozinho**. Barra **Texto**: alinhar à esquerda,
  centro, direita ou justificado; em cima, no meio ou embaixo; negrito (Ctrl+B) e itálico (Ctrl+I); A−/A+ para o
  tamanho da letra; "Limpar formatação". Sai igual no PDF e no Excel. Dois cliques num aluno abrem a troca
  (com o motivo de cada um, pelas regras do rodízio). Data/Oficial de Dia/Adjunto, observação e pelotões da
  manutenção escritos ali valem **só naquele dia**; o resto do formato vale daqui para frente (ou só no dia).
  Se o dia ainda não tem escala, a aba oferece "Gerar a escala deste dia". No celular a folha se ajusta à tela.
- **Editar como no Excel** (o mesmo editor, também pelo botão "Editar documento"): a escala aparece como no papel.
  Clique numa célula (Ctrl/Shift + clique para várias) e use a barra: **cor do fundo** e **cor da letra** (as cores
  do Excel dos originais), **Editar texto** (ou dois cliques; Enter termina), **+ Seção abaixo**, **Tirar linha** /
  **Voltar linha** (a linha tirada aparece riscada e não sai no PDF), **+ Seção guardada…**. Numa seção acrescentada:
  **+ Linha**, **− Linha**, **+ Coluna**, **− Coluna**, **Juntar com a de cima**, **Separar**, **+ Linha livre**,
  mudar de lugar, **Guardar para outros dias**, **Apagar seção**. Células de aluno não se escrevem (os alunos saem do
  rodízio; dois cliques leva ao "Trocar"). Tudo sai igual no PDF e no Excel.
  **Voltar ao padrão** tira tudo o que foi acrescentado e mudado, daqui para frente.
  O código: `escalas/grade.py` (o desenho único da escala), `static/js/editor_escala.js`, `escalas/views.py:editor_visual`.
- **Seções extras** (também no "Editar em formulário"): acrescente, só naquele dia, o que não é padrão, como se fazia no Excel.
  Exemplo real (02/12/2026): faixa azul "INSTRUÇÃO DE ARMAMENTO E TIRO POLICIAL - ESTANDE" com as colunas
  PELOTÕES | LOCAL | OFICIAL DE SEGURANÇA | HORÁRIO, as linhas e as observações (UNIFORME, EQUIPAMENTO).
  Escolha onde entra, a cor da faixa (as mesmas do Excel), as colunas e as linhas (células separadas por `|`;
  **célula vazia junta com a de cima**; `//` quebra a linha dentro da célula). Dá para **tirar** a seção,
  **guardar** para usar em outros dias (Cadastros › Seções guardadas) e **copiar** as seções de outro dia.
- **Até quando vale:** ao salvar, escolha **Daqui para frente** (padrão) ou **Só neste dia**. "Daqui para frente":
  as próximas escalas do mesmo tipo de dia (dia útil, sábado, domingo/feriado) saem nesse formato, inclusive as já
  geradas, até alguém mudar ou tirar; os **alunos continuam pelo rodízio**. "Só neste dia": no dia seguinte volta o
  formato de antes. A tela mostra de onde veio o formato ("vem da escala de 02/12/2026").
- **Destaque na linha HORÁRIO:** texto em vermelho sobre amarelo (ex.: "DISPOSITIVO 1 DE ORGANIZAÇÃO DA TROPA").
- **Baixar PDF** · **Compartilhar no grupo** (celular, exige HTTPS) · **Abrir PDF** · **Excel**.

O arquivo sai como `ESCALA DE SERVICO INTERNO CFP - 09.12.26 (QUARTA-FEIRA).pdf`, **igual aos originais assinados**:
moldura, brasão do Estado do Pará à esquerda e da PMPA à direita (já vêm no sistema, em `static/brasoes/`;
para trocar, envie outras imagens em Cadastros › Configuração), cores medidas nos originais e sempre **uma página**.
No domingo/feriado sai "ALUNO DE DIA DA 2ª CIA CFP" (campo "texto depois da companhia" do modelo).

Os alunos **não têm grade A/B**. As grades são só dos monitores.

## Importar planilhas

Na tela **Importar** (só administrador), envie um arquivo .xlsx ou .csv. Há planilhas-modelo para baixar.
- Alunos: `NUMERO`, `NOME` (+ `PELOTAO`, `NOME COMPLETO` opcionais)
- Monitores: `POSTO`, `NOME`, `GRADE` (+ `MATRICULA` opcional)

## O que o comando acompanha

- **Painel do dia:** a situação de hoje e os alertas.
- **Relatório:** frequência dos monitores, serviços por aluno, impedimentos, substituições e material pendente em qualquer período.
- **Ficha do aluno** (clique no nome do aluno): serviços, impedimentos, material e todas as alterações que o envolvem.
- **Registro:** tudo o que foi alterado, com filtros por data, tipo, usuário e texto. Inclui o que é feito em Cadastros.

---

## Onde fica cada coisa

| Pasta / arquivo | O que tem |
|---|---|
| `escalas/regras.py` | **Todas as regras da escala**: disponibilidade, folga, rodízio, geração automática e substituição pelo sobreaviso. Para mudar uma regra, mexa aqui. |
| `*/models.py` | As tabelas do banco (aluno, monitor, impedimento, item, cautela...). |
| `*/views.py` | O que cada tela faz ao abrir ou ao receber um clique. |
| `*/templates/` e `templates/` | O HTML das telas. |
| `static/css/sistema.css` | Cores e visual. As cores ficam no início do arquivo (`--accent`, `--bg`...). |
| `static/js/sistema.js` | Pequenos comportamentos: confirmação de exclusão, envio automático e atualização do painel. |
| `config/settings.py` | Configurações gerais (banco, fuso horário, segurança). |
| `config/urls.py` | Os endereços de cada tela. |
| `core/management/commands/` | Os comandos `configurar_inicial` e `carregar_exemplo`. |

### Ajustes que não precisam de código

Entre em **Cadastros** (no menu, só para administradores) ou em `/admin`. Lá dá para:

- cadastrar e editar **monitores**, **alunos**, **itens** e **tipos de material**;
- mudar as **funções da escala** e o número de vagas de cada uma (por exemplo, incluir "Sentinela" com 2 vagas);
- alterar a **configuração**: data de referência da Grade A, folga mínima e dias para o alerta de material;
- criar **usuários** para cada monitor.

---

## Funciona sem o Claude, sem internet e sem custo

O sistema Python **não depende do Claude nem de nenhum serviço pago**:
- tudo é software livre e gratuito (Python, Django, SQLite, reportlab, openpyxl, pypdf, pillow);
- o PDF é gerado no próprio computador; brasões e fontes vêm junto com o sistema (nenhum arquivo é buscado na internet);
- pode rodar num computador do CFAP e ser acessado pela rede interna, pelo navegador (computador ou celular no Wi-Fi do CFAP);
- o Claude só foi usado para escrever o código. A página do claude.ai (`pagina-online/`) é outra coisa e depende do claude.ai.

## Duas partes do projeto

1. **Página online** (`pagina-online/escala.html`): a escala de alunos que vocês usam hoje no claude.ai. Veja `pagina-online/LEIAME.md`.
2. **Sistema completo em Python/Django** (o restante deste repositório): escala, monitores e grades, cautela de material, perfis de acesso, relatórios. Precisa ser instalado num computador ou servidor do CFAP.

## Trabalhando em dupla (Git)

1. Antes de começar: `git pull`
2. Faça as alterações e teste (`python manage.py runserver` e `python manage.py test`).
3. Depois: `git add .` → `git commit -m "o que foi feito"` → `git push`

Se mudou algum `models.py`, rode `python manage.py makemigrations` e envie também os arquivos novos da pasta `migrations/`.

---

## Antes de usar de verdade (produção)

- [ ] Definir as variáveis de ambiente `CFAP_SECRET_KEY` (valor longo e aleatório), `CFAP_DEBUG=0` e `CFAP_ALLOWED_HOSTS` (endereço do servidor).
- [ ] Trocar o SQLite por **PostgreSQL** em `config/settings.py`.
- [ ] Servir com Gunicorn ou Waitress e HTTPS, em servidor aprovado pela instituição.
- [ ] Rodar `python manage.py collectstatic`.
- [ ] Configurar backup diário do banco.
- [ ] **LGPD:** dispensa médica é dado de saúde. Registre só o tipo e o período, nunca o diagnóstico ou CID, e limite quem pode ver.
