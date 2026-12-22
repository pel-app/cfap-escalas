# Contexto do projeto — Escalas CFAP

Projeto para o CFAP (Centro de Formação e Aperfeiçoamento de Praças "Cel Moreira", PMPA), pedido pelo
Chefe do Corpo de Alunos. Fale sempre em **português do Brasil**, de forma simples: quem pede as mudanças
não é programador.

## Regra principal: FACILITAR

O objetivo do sistema é **facilitar o trabalho de quem faz a escala**. Toda criação ou melhoria deve
deixar o uso mais simples, nunca mais complicado:
- menos passos e menos toques; o que dá para ser automático, é automático (com opção de mudar);
- funcionar bem no **celular** (Android e iPhone) e no computador — conferir sempre na largura de celular;
- textos curtos e claros, em português simples; nada de termos técnicos na tela;
- as opções aparecem **onde a pessoa está mexendo** (ex.: menu junto da célula tocada), sem precisar procurar;
- nada se perde: salvar sozinho, poder desfazer, pedir confirmação antes de apagar;
- não depender do Claude para usar (o Claude só cria e muda o sistema).
Na dúvida entre duas soluções, escolha a que exige menos esforço de quem usa.

## As duas partes

1. **Página online em uso** — `pagina-online/escala.html`, publicada no claude.ai em
   **https://claude.ai/artifact/JZ6KMvtqdTWiJYoiSDTu1y** (nome "Escalas CFAP").
   É a parte usada no dia a dia. Leia `pagina-online/LEIAME.md` antes de mexer.
2. **Sistema completo em Python/Django** — o resto do repositório (escala de serviço interno, monitores, grades A/B,
   cautela de material, perfis de acesso, relatórios). **É o caminho definitivo**: funciona sem o Claude, sem internet
   e sem custo. A escala de serviço interno já tem tudo o que a página online tem (PDF oficial em `escalas/pdf.py`,
   conteúdo do documento em `escalas/documento.py`, alterações em `alunos/alteracoes.py`, painel Trocar em
   `escalas/regras.py:candidatos`). Ainda não está instalado num computador do CFAP. Testes: `python manage.py test`.
   **Não adicione dependência de serviço externo** (CDN, fontes da internet, APIs pagas).

## Destino futuro: Cloudflare institucional (decisão do usuário, 21/12/2026)

- **Dois sistemas independentes** (explicado pelo usuário, 21/12/2026):
  1. **Sistema do CFAP** (do outro aluno): onde os alunos registram as alterações; perfis de aluno, xerife, Aluno de Dia, Auxiliar ao Oficial de Dia…
  2. **Escalas CFAP** (deste repositório, do usuário).
  Única ligação: o sistema do CFAP **alimenta** as Escalas por API (alterações) e terá um **botão que leva** às Escalas. Cada um com seu código e seu banco.
- **Só o usuário edita o código das Escalas.** O repositório fica PRIVADO (usuário vai mudar, 21/12/2026). Hoje está em contas pessoais;
  quando estiver tudo pronto, passar para contas/e-mail/domínio **institucionais** (como o outro aluno está fazendo), sem dados pessoais do usuário.
- O sistema será **institucional e independente** (sem contas pessoais nem Claude). Destino previsto: a **conta
  institucional da Cloudflare** do CFAP (Workers/Pages + banco **D1**), a mesma do sistema oficial do CFAP (Área do Aluno,
  feito por outro aluno). Supabase não é necessário para as escalas.
- Plano do usuário (21/12/2026): **continuar editando agora; depois migrar e SAIR do PythonAnywhere** (ele fica no ar até a migração).
- Migrar **só depois** que o domínio institucional estiver funcionando. **Por enquanto NÃO ligar ao sistema do outro aluno.**
  A única ligação é CFAP → Escalas (alterações, `LIGAR-SISTEMA-CFAP.md`); as Escalas não mandam nada para lá sem o usuário pedir.
- Até lá, o Django continua valendo como está (regra acima). A página migra fácil: `static/pagina/ponte.js` imita
  `window.claude`; na Cloudflare basta um Worker com D1 fazendo os endpoints de `pagina/api` (dados, gravar, trava,
  publicar, importar) + a entrada de alterações. As telas do `/painel/` (Python) teriam de ser refeitas ou ficar à parte.
- **Regra para toda mudança nova na página:** usar só a camada de dados (`db`, `user`, `artifact`, `downloads`),
  nunca algo exclusivo do claude.ai (IA, conectores, etc.), para a migração continuar possível.
- Onde podem ficar dados de alunos e servidores: confirmar com a TI da PMPA (LGPD).

## Regras da escala (combinadas com o usuário — não mude sem ele pedir)

- Documento: "ESCALA DE EXPEDIENTE E SERVIÇO INTERNO CFP", no layout dos PDFs oficiais assinados
  (moldura, brasão do Estado à esquerda e da PMPA à direita, cores medidas nos originais, uma página).
- **Dispositivo de organização da tropa** (só dias úteis): rodízio configurável — **SUBINDO 1→2→3 desde 16/12/2026 (padrão, pedido do usuário: assinadas 11/12 = 1, 14/12 = 2, 15/12 = 3; ref `dispRefData` 2026-12-15 = 3, migração `dispVersao` 3); antes era descendo 3→2→1 (
  escalas assinadas 30/11/2026 = 3, 01/12 = 2, 02/12 = 1, 03/12 = 3, 07/12 = 1; sábado, domingo e feriado
  SEM dispositivo e NÃO contam no rodízio — confirmado pelo usuário com as escalas assinadas de 30/11 a 07/12)**, subindo, fixo por dia da semana ou não usar.
  Sai como **destaque vermelho sobre amarelo na linha do HORÁRIO** ("DISPOSITIVO 2 DE ORGANIZAÇÃO DA TROPA"),
  não como linha da turma. O número não passa para os dias seguintes no "formato daqui para frente".
  O número fica gravado na escala ao ser gerada (escalas antigas = 3). Página: Escala › Configurações da escala; Python: Cadastros › Configuração.
- Modelos: **dia útil = Parque da Cidade (dispositivo em rodízio)**, **sábado** (balizadores 06H00/14H00),
  **domingo/feriado** (só Auxiliar e Aluno de Dia, com "CIA CFP").
- **Aluno de Dia: um pelotão por dia em cada companhia** (5ª CIA: 21º, 22º, 23º, 24º, 25º e volta ao 21º);
  dentro do pelotão, do **menor número para o maior** (2101, depois 2102…), continuando de onde parou.
- **Auxiliar ao Oficial de Dia: um pelotão por dia, SUBINDO (21º → 22º → 23º → 24º → 25º → 26º, assinadas de 10 a 14/12/2026 — "prova dos nove"; antes estava descendo por engano), passando por todos os pelotões das 5 companhias**, pegando o
  **mais moderno** (maior número) de cada pelotão; na volta seguinte, o número abaixo.
  **Dentro do pelotão continua do número seguinte ao último que cumpriu** (Aluno de Dia 723 → 724; Auxiliar 2541 → 2540), dando a volta
  (`filaDoPelotao` gira a partir de `ultimoNoPelotao`, que conta também o SOBREAVISO — ele é o titular do dia seguinte, mesmo sem a escala
  desse dia registrada). Titular "atrasado" no rodízio (14/12: tit 26º, sob 25º) → o sobreaviso segue depois do mais adiantado (`base` em gerarEscala0).
  Escalas assinadas de 10, 11, 12, 14 e 15/12/2026 gravadas na página (a de 15/12 substituiu a gerada pelo sistema; cópia da anterior em `pagina-online/copias-dados/antes-assinada-15-12/`) (`importadaDe`) como histórico; a de 13/12 (domingo) não foi enviada.
- Nas duas: impedido é pulado e **entra no 1º dia livre, na frente, para cumprir o que perdeu** (vaga marcada `dev`/`perdeu_vez`,
  não mexe no rodízio do pelotão; o sobreaviso de ontem fica de sobreaviso de novo e assume no dia seguinte).
  Demais funções: ordem numérica seguida.
  O número do aluno indica o pelotão (1018 = 10º pelotão). 2ª CIA = 6º–10º pel, 3ª = 11º–15º… 6ª = 26º–30º.
- **O sobreaviso de hoje é o titular de amanhã.**
- **Só a escala PUBLICADA vale no rodízio** (pedido do usuário, 15/12/2026): rascunho pode ser apagado e gerado de novo e sai com os MESMOS alunos.
  `valeNoRodizio(d)` = publicada, ou rascunho de hoje em diante (para os dias seguintes não repetirem); rascunho de dia passado não publicado não conta.
  `datasAntes`/`contagem` só olham os dias ANTES (rascunhos dos dias seguintes não mudam o resultado). Gerar de novo/Refazer ou publicar um dia
  refaz os rascunhos seguintes sem troca à mão (`refazerSeguintes`). Botão "🗑 Apagar este rascunho" (2 toques, `apagar-dia`, só rascunho) na
  escala e no documento; "Apagar as escalas em rascunho" (Configurações) NÃO apaga as publicadas — antes "Apagar todas as escalas" apagou as
  assinadas de 10–14/12 (foram devolvidas das cópias em `pagina-online/copias-dados/escalas-assinadas/`).
- **Não repetir** (pedido do usuário, 16/12/2026): na geração automática NENHUMA função repete até todos do pelotão/grupo cumprirem
  (Aluno de Dia/Auxiliar: `contagem`; Balizadores/Hasteamento/Dobra: `seqPelotao` põe quem já fez no fim). A escolha **manual** pode repetir,
  não é bloqueada, mas avisa "Já foi <função> em dd/mm" (`motivo`, todas as funções). Antes do sistema não há registro: pelotão sem registro
  (ou atrás) continua da POSIÇÃO ESTIMADA pelos outros pelotões do grupo (mediana; `posEstimada`/`comEstimativa` em `ultimoNoPelotao` e,
  para Hasteamento/Dobra, `ultimoDaFila`) — ex.: 5ª CIA em 2222/2321/2422/2524 → 21º continua do 2123; Dobra perto de 29–31. Balizadores sem estimativa
  (as assinadas recomeçam no 01 do pelotão). Folga `ATRAS`=5: pelotão até 5 números atrás dos outros segue normal; mais atrás que isso (ex.: 2101 com o 21º... em 2122) pula para a posição estimada, e o sobreaviso nessa situação NÃO é promovido (`jaCumpriuAntes` em gerarEscala0: 15/12 sob 2101 e 3001 → 16/12 titulares 2122 e 3023). Ao abrir a página, os rascunhos de hoje em diante são refeitos pelas regras (`geracaoAutomatica` → `refazerSeguintes`). **Troca feita à mão fica** (erro corrigido em 16/12/2026, relatado pelo soldado que usa no PC: "Trocar aluno" voltava sozinho para o aluno da regra): `definirVaga` marca `v.mao`; `refazerSeguintes` e `refazerFuncPel` pulam o dia com `v.manual || v.mao` (antes só `manual`, que é marcado só quando a escolha tem aviso amarelo).
- **Manutenção = UMA COMPANHIA POR DIA** (assinadas: 10/12 = 5ª CIA, 11/12 = 6ª, sáb 12/12 = a de sexta), ordem 2ª→6ª; sábado repete a de sexta;
  os locais giram dentro da companhia a cada volta (`gerarManutencao`). 14/12 foi feita à mão.
- **Uma função por dia** por aluno.
- **Alterações** (DM, fora do CFAP, licença, férias, missão…) bloqueiam o aluno **do início ao último dia,
  inclusive, e mais UM DIA depois** (dia a mais; se nesse dia lançar nova alteração, continua fora). Ex.: DM 06–08,
  09 é o dia a mais, escalado a partir de 10. O motivo aparece na tela. Escalado com alteração → aviso no Início.
  **Duas situações** (pedido do usuário, 14/12/2026): "Fora do CFAP (e sem serviço)" ou "No CFAP, mas sem serviço" — as duas tiram da escala (RCO, Aluno de Dia, Auxiliar…), só a primeira tira do efetivo presente. Campo `ef` ("fora"|"serv") na alteração, escolhido ao lançar ("O aluno fica"), na conferência e na lista "Todas"; sem `ef` vale o padrão do tipo (`efPadrao`: **DM = no CFAP sem serviço**, os outros = fora). Página: `EFEITOS`, `efAlt`, `foraCfap`, `pillEf`. Ainda NÃO no Python.
  Página: `DIA_A_MAIS`, `voltaEm`, `impedimento`; Python: `alunos.models.DIA_A_MAIS`, `Planejador.impedimento`, `devedores`.
  **Tipos de alteração = lista do SICFAP** (pedido do usuário, 14/12/2026; página `TIPOS_IMP`/`tipoDoTexto`, Python `pagina/sistema_cfap.TIPOS`/`_tipo`):
  F Falta (fora do CFAP, SEGUE na escala: foi escalado, o sobreaviso assume) · LTSP Licença p/ trat. saúde própria (fora, dia a mais) ·
  F.CFAP Fora do CFAP autorizado — missão, serviço fora, concurso, viagem, férias… (fora) · AT Atraso (só registro) · DM (no CFAP sem serviço, dia a mais) ·
  FF Fora de forma (só registro — usuário: não importa, a escala é sempre do dia seguinte) · FX Faxina (só registro) · DI Destino ignorado (fora, segue na escala) · **DE Desligamento = sai do efetivo para sempre** a partir do início (usuário confirmou): `desligado()` tira de `S.ativos` (total do efetivo cai), `impedimento` bloqueia sem fim, `voltaEm`=`DESL` ("desligado"), não é apagada na limpeza de 60 dias; apagar a alteração traz o aluno de volta. Python: Impedimento do DE vai até 31/12/2099.
  Efeitos `ef`: fora | foraEsc | serv | reg (só fora e serv tiram da escala; fora e foraEsc tiram do efetivo). **Dia a mais só DM e LTSP** (`dm:1`; no Python ainda vale para todos).
  SV (Serviço) NÃO é usado. Do SICFAP/API entram só os tipos da regra; SV e desconhecidos são ignorados. No /escala/ (Impedimento) só entram DM, LTSP, F.CFAP e DE (`TIPO_COMPLETO`). Nomes antigos (Férias, Missão, Licença…) são lidos como F.CFAP/LTSP.
- Ponto de partida dos rodízios: foi criado e TIRADO a pedido do usuário ("só deixa a regra"); não recriar sem ele pedir.
- Balizadores e duplas das missões: alunos seguidos do mesmo pelotão.
- **Rodízio das funções por pelotão** (pedido do usuário, 14/12/2026; página `FUNC_PEL`, `gerarFuncPel`, `refazerFuncPel`; ainda NÃO no Python):
  **Balizadores** = 8 alunos (4 duplas) de UM pelotão por escala, o pelotão avança a cada escala (`gerarBaliz`); pelotão impedido
  (tiro, estande… `S.cfg.pelFora` {dia:{pel:motivo}}, marcado na tela do pelotão — o usuário preferiu assim, depois de testar na escala do dia) OU escrito no documento da escala do dia
  (pedido do usuário: pelotão em operação/missão/serviço): `pelDoDoc` lê as partes ACRESCENTADAS (`doc.blocos`: título, colunas, linhas, notas) e acha
  "23º PEL", "23º PELOTÃO", "21º AO 25º PEL" (`pelotoesNoTexto`); `pelForaDe(data)` junta os dois (cache `PF_CACHE`/`PF_VER`; ao gerar usa o doc
  que a escala vai ter, `GER_DOC`). Pelotão fora = `impedimento` devolve `{pel:1}` para TODOS os alunos dele (sai de todas as funções, Aluno de Dia
  e Auxiliar inclusive; quem já estava escalado aparece como bloqueio com "Substituir"). Ao salvar o documento (`edSalvar`/`salvarDocDepois` →
  `docPelotoes`) refaz as 4 funções e avisa. Parte acrescentada "daqui para frente" passa para os dias seguintes = o pelotão continua fora até tirar a linha.
  **Aluno escrito no documento** (pedido do usuário: "qualquer edição feita lá que impeça o aluno"): `alDoDoc`/`alForaDe` acham nº de aluno
  (3–4 dígitos, `alunosNoTexto`; ignora datas, anos "2026/2027", horas, "23º") nas partes acrescentadas e nas células mudadas à mão
  (`textosCel`/`textosDia` — destas só conta quem NÃO está nas vagas do dia); esse aluno fica ocupado no dia: `impedimento` devolve `{ocup:1}`
  ("Já tem função neste dia — no documento: …"), sai das outras funções (refaz as 4 por pelotão; Aluno de Dia/Auxiliar ficam com "Substituir"). ou sem 8 livres é pulado e fica PENDENTE
  (`rod.baliz.pul`), entrando na frente na próxima escala em que puder (`pend:1`). **Hasteamento/Arriamento** = promove a dupla
  que fez a **Dobra** na escala anterior (dispensada da folga só desse serviço); senão 2 seguidos do mesmo pelotão.
  **Dobra** = 2 seguidos do pelotão ANTERIOR ao do hasteamento (assinada 14/12/2026: hasteamento 14º 1428/1429, dobra 13º 1327/1328),
  então o Hasteamento desce 14º → 13º → 12º… (sem dupla para promover, também desce: `proxPelotoes(f, data, true)`). **Mestre de Cerimônia** = 1 aluno + 1 aluna do pelotão do MATERIAL DO PALANQUE do dia (pedido do usuário 14/12/2026;
  assinada 14/12: palanque 28º, mestre 2806/2808), por SORTEIO no pelotão (quem fez menos primeiro; semente = data, `sorteio`/`mestreNoPelotao`);
  Configurações da escala › "Mestre de Cerimônia": `S.cfg.mestreModo` palanque|rodizio e `mestreEscolha` sorteio|ordem (mudar refaz os rascunhos);
  pelotão do palanque impedido → rodízio; filas separadas por sexo (aluna gira mais cedo). Sexo: aluna marcada `s:"F"` (4º item em cfap/alunos),
  botão "aluno/aluna" na lista "Ver alunos" do pelotão; sem nenhuma aluna marcada, sai 2 seguidos (`semSexo`).
  Cada fila continua de onde parou (último que cumpriu no pelotão); estado gravado na escala (`e.rod`). Uma função por dia; folga do dia seguinte vale.
  Marcar/tirar impedimento refaz essas 4 funções nas escalas em rascunho daquele dia em diante (sem vaga manual).
- Tudo do documento pode ser mudado à mão antes de baixar; sem mudanças, "Gerar e baixar PDF" sai direto.
- Grade A/B é **só dos monitores**, nunca dos alunos.
- **O formato do documento vale daqui para frente** (seções extras, destaque, turma, textos): cada escala nova copia o
  da última do mesmo modelo, até ser mudado; "só neste dia" não passa adiante. Os alunos nunca são copiados (rodízio).
  Regras em `escalas/regras.py` (`formato_herdado`, `aplicar_daqui_para_frente`).
- PDF, Excel e editor visual saem todos de `escalas/grade.py` (uma grade de 5 colunas). Mudou o layout? Mude lá.
  Edições à mão ficam em `EscalaDia.ajustes`: `estilos`, `textos_celula`, `ocultas`, `blocos`, `destaque_turma`...
  Estilo Excel no editor (menu da célula): linha inteira pode ser **dividida** em 2–5 colunas (`divisoes` {chave_linha: larguras},
  larguras somam 5), seções acrescentadas têm `larguras` próprias e célula `"<<"` = juntada com a da esquerda (vazia = junta com a de cima), `"<>"` = em branco. "Inserir linha vazia": linha de uma célula com "-", mostrado como traço comprido "—" (some ao editar; com cor de fundo vira `"<>"`). Célula de linha vazia sem uso (`c.pend`: traço ou pedaço vazio da divisão, sem cor) mostra "escreva aqui" piscando em vermelho fraco só na tela (`ed-pend`; some ao escrever ou pintar) e "Baixar PDF" baixa direto (célula vazia sai EM BRANCO no PDF; só um lembrete depois — pedido do usuário); cada linha vazia é seção de 1 coluna (`umaCol`) e pode ser dividida (`divisoes`). "Inserir quadro novo" saiu do menu a pedido do usuário. **Apagar linha da borda** (pedido do usuário, 16/12/2026; menu da célula › "Apagar linha da borda", `edBorda`, `LADOS_ED`): apaga o risco de baixo/cima/direita/esquerda da célula para formar um quadro maior (como o "06H45MIN ATÉ O NECESSÁRIO"); fica em `estilos[k].sem` (["b","t","d","e"]); as duas células VIRAM UMA SÓ (pedido do usuário): `juntarPorBorda` no fim de `montarGrade` junta com a vizinha do mesmo tamanho (rowspan / largura), texto = o da que não está vazia, `c.lig` guarda as juntadas, `c.lados` = qual célula guarda cada lado; opção "Separar as células de novo" (`borda:separar`). Sem vizinha do mesmo tamanho só some o risco (tela `border-*-style:hidden`, PDF coberto com a cor da célula, `apagadas`). Ainda NÃO no Python. Assinatura do PDF: `yAss` = fim da tabela + 26 pt (era 27,1; o cargo encostava na moldura).
  Larguras e alturas LIVRES (arrastar bolinhas azuis da célula tocada; no computador, a borda): página `doc.bordasLinha` {chave_linha: 4 divisas em %} — só a linha tocada (+ as presas por célula juntada, `edLinhasDaDivisa`); `doc.bordas` {grupo} = formato antigo; ímã: puxa para divisas de outras linhas a menos de ~9px (guia laranja)
  e `doc.alturas` {chave_linha: pontos}; célula que já existe dividida só ela: `doc.divCel` {chave_célula: frações} (pedaços `k~1`…, menu "Dividir esta célula", bolinha tipo "s"); `bordasDe`/`gradeFina` juntam as divisas numa grade fina (tela e PDF). Ainda NÃO no Python.

## Como publicar uma mudança na página online

- Só quem tem **permissão de edição** na página consegue publicar (o dono compartilha pelo menu Compartilhar).
- A página guarda os dados no armazenamento do claude.ai (coleções `cfap` e `escalas`). **Não apague nem
  altere esses dados** sem pedido explícito; não use dados fictícios no lugar dos reais.
- A versão no ar pode ter um bloco `<script type="application/json" id="dados-publicos">` mais novo que o
  arquivo do repositório (é a "versão pública" para quem abre o link sem login). **Antes de publicar, leia a
  versão no ar e preserve esse bloco**, ou peça ao usuário para marcar a escala como publicada de novo depois.
- `CABECA` e `MARCACAO` no início do script precisam continuar iguais ao topo do arquivo.
- Depois de publicar, atualize `pagina-online/escala.html` no repositório com a mesma versão.

## Pendências conhecidas

- Lista REAL de alunos na página desde 14/12/2026 (1.045, "Relação de nome de Guerra", 6º–30º pel; cópia dos dados de teste em
  `pagina-online/copias-dados/antes-lista-real-2026-12-14/`). Escala de 14/12 = a ASSINADA (gravada à mão, `importadaDe`). As 5 alterações de teste
  foram apagadas (usuário autorizou). Alunas ainda NÃO marcadas. Escalas assinadas de 10, 11 e 12/12 também gravadas (14/12/2026).
- O link público (atualizado ao tocar "Marcar como publicada"; não há mais botão próprio) ainda não foi feito com dados reais.
- Sistema Python ainda sem servidor (PostgreSQL, HTTPS, backup — ver README).

## Online e app (sem depender do Claude)
- Produção: `preparar_servidor.py` (PythonAnywhere; cria `.env` fora do Git, venv em ~/.venvs/cfap, dados em ~/cfap-dados)
  e o guia `COLOCAR-ONLINE.md`. Atalho para atualizar pelo celular (o console não deixa colar): `sh cfap-escalas/at` (arquivo `at` na raiz = git pull + atualizar); nas explicações ao usuário, dê esse comando curto. settings lê `.env` (CFAP_SECRET_KEY, CFAP_DEBUG=0, CFAP_ALLOWED_HOSTS, CFAP_ORIGENS,
  CFAP_DB_PATH, CFAP_ARQUIVOS, CFAP_SESSAO_DIAS). Sem DEBUG: cookies seguros e redireciona para https.
- App instalável: `core/app.py` (manifest.webmanifest, sw.js na raiz, /offline/), ícones em static/app/.
  O service worker guarda telas visitadas para consulta offline; sem login, o cache é apagado.
- Dados da página: na página, Configurações do sistema › "Baixar cópia dos dados" (`exportarTudo`, formato `cfap-escalas-pagina`);
  aqui, Importar › Dados da página (`core/dados_pagina.py`). Não substitui dias já existentes; não duplica alterações.
- **Alterações vêm do sistema do CFAP** (os xerifes registram lá; este sistema só recebe): `POST /api/sistema-cfap/alteracoes/`
  com `Authorization: Bearer CFAP_CHAVE_SISTEMA` (`pagina/sistema_cfap.py`, guia `LIGAR-SISTEMA-CFAP.md`). Ativar no servidor:
  `python3.13 preparar_servidor.py ligar-sistema-cfap` (cria a chave e `CFAP_SISTEMA_LIGADO=1`). O lançamento aqui (documento e
  à mão) fica sempre na tela; alterações com `origem:"sistema"` (id `sis-…`) não se apagam aqui.
  Teste: "Sistema dos Xerifes (teste)", tela SEPARADA no site, `/sistema-cfap-teste/` (`pagina/sistema_teste.py`, login do site):
  só SOBE DOCUMENTO (PDF/Word/planilha/texto) → confere → envia; dia simulado em `simulacao/`. Grava pelo mesmo
  caminho do sistema real (`sistema_cfap.aplicar`) e aparece sozinho na página E no /escala/ (`Impedimento` com
  `documento="sistema:<id>"`; cria o `Aluno` que só existe na lista da página); some (404) quando ligado.
  **App separado no celular = app Xerifes no GitHub Pages** (`docs/xerifes/`, https://pel-app.github.io/cfap-escalas/xerifes/,
  Pages: branch main, pasta /docs), com **banco próprio no Supabase** (pedido do usuário; `docs/xerifes/config.js` = URL + anon key;
  login e-mail/senha; lê o documento no celular com libs em docs/xerifes/lib). Um gatilho no banco (SQL pronto, com site e chave,
  na tela /sistema-cfap-teste/; texto em `pagina/xerifes_api.SQL_SUPABASE`) chama `POST /api/xerifes-teste/receber/` (chave
  `ChaveXerifes`, criada sozinha no banco do site) a cada lançamento/correção/exclusão; "Reenviar tudo" manda completo=true.
  Só mexe nas alterações de teste (ids sis-teste-…). No mesmo endereço do site o Android abre tudo no app CFAP: por isso o GitHub.
  Artifact do claude.ai NÃO consegue enviar dados para o site (CSP connect-src 'self' — testado), por isso o teste fica no site.
  O quadro "De onde vêm as alterações" foi tirado da aba Alterações a pedido do usuário.
- **Página → /escala/ no mesmo site** (`pagina/ponte_escala.py`): alunos da página viram `Aluno` (quem sai fica inativo),
  monitores com grade A/B viram `Monitor`, e o rodízio de Oficial de Dia/Adjunto da página (`rodUm`) preenche
  `EscalaDia.oficial_dia/adjunto` em branco. Roda em `garantir_escalas`, `gerar_dia` e na tela Escala. Roteiro: `simulacao/ROTEIRO.md`.
- **Cópia de segurança** (`core/copias.py`): middleware `CopiaDoDia` guarda sozinho, no 1º acesso do dia, `cfap-AAAA-MM-DD.sqlite3`
  em `~/cfap-dados/copias` (14 dias). Tela **Cópias** (`/copias/`, só administrador): baixar a de agora ou de um dia.
  `preparar_servidor.py atualizar` guarda `antes-de-atualizar-…` antes de migrar; `voltar-copia` restaura (pergunta qual, guarda a atual antes).
- **Quadro de Missões** (monitores; aba **Missões** da página, `cfap/missoes`): um quadro por dia, GU troca todo dia
  (ref 10/12/2026 = BRAVO, 11/12 = ALFA). Dia novo copia o último quadro da mesma GU (extras "só neste dia" não passam);
  Oficial de Dia vem de `servDia`. Gera hoje e amanhã sozinho (`qmAuto`); ajuste tocando na linha do documento; PDF em `montarQM`.
- **Aba Escala = todas as escalas** (pedido do usuário): `#escalas` (`vEscalas`) mostra as 3 escalas do sistema com os nomes oficiais (Escala de Expediente e Serviço Interno CFP, Escala de Oficial de Dia, Quadro de Missões) e atalhos — Serviço interno
  (alunos: abrir hoje/amanhã → `#documento`, PDF de hoje, todos os dias), Oficial de Dia (`#escala-of` = `vServico` com `soOf`: quadro do mês,
  Operações e "Adicionar dados e configurar escala"; PDF do mês; Ver e mudar) e Quadro de Missões (`#missoes`; a aba Missões saiu do menu).
  Servidores: Oficiais (3 quadros SEPARADOS e já abertos, pedido do usuário, `vOfAjustes(x, [], "dados")`, `.sv-sep`: Afastamentos; **Grades** = cada oficial dentro da sua grade ALFA/BRAVO/sem grade, na ordem do rodízio (`qoGrade`, ordem da assinada), caixinha para mudar de grade; **Lista de oficiais** = antiguidade `geraOf.ordem` com ↑↓, ✕ e + Acrescentar — `S.serv.listaOf` é copiada dela em `qoGuardarCfg`, uma lista só) | Adjuntos | Monitores;
  na Escala de Oficial de Dia fica "Configurar escala" (Quem começa e "Rodízio do Oficial de Dia" = `rod("of")` sem caixa dupla: modo **"regra"** (padrão, pedido do usuário; `rodCfg` usa "regra" até alguém escolher outro, marcado `v2`) mostra `vRegrasOf` (regras de `qoGerar` + próximos 10 dias) e `rodUm("of")` pega o OF da escala do mês; "ordem" e "não usar" continuam como opções; na Escala a escolha é em cartões explicados `.rod-op`, rádio `data-rod="of.modo"`) e "Rodízio do Oficial de Operações" (`vRodOps`, `geraOf.opsModo`: "grade" = padrão, grade do fds ALFA/BRAVO; "fila" = todos num rodízio só, mais antigo→mais moderno; "nao" = à mão: ao escolher, tira os `fixosOps` de hoje em diante e todos os fds ficam "---" para escolher (pedido do usuário); a escolha feita depois fica em `fixosOps`; mudar refaz a escala de hoje em diante, fds passados ficam).
- **Aba Servidores** (pedido do usuário, "Amostra 1"): abas **Oficiais | Adjuntos | Monitores** (`ui.servAba`, `data-sv-aba`).
  Oficiais = quadro do mês (`vOfMes`: mês, pronta/"Não gerada", botões lado a lado `.sv-bts` (o quadro Hoje/Amanhã saiu a pedido do usuário), botão "Ver todas as escalas" (`vHistOf`: os 12 últimos meses gerados; tocar no mês abre as versões dele — Gerada, Gerada de novo, Versão anterior (como estava antes do 1º Gerar) — até 5 por mês (`HIST_MAX`, pedido do usuário), cada uma com PDF por `montarQO(mes, ver)`; guardadas SÓ ao tocar em Gerar/Gerar de novo (pedido do usuário; mudar algo não cria versão; "atual" só se igual à escala de agora). Dados: `cfap/histOf-AAAA-MM` {lista:[{mes,tipo,em,q:{n,d},af}]} por mês e índice `cfap/historicoOf` {meses, lista antiga}; `histRegistrar` só grava depois de ler as versões do mês (`histOuvir`)), Ver e mudar, Baixar PDF, Gerar de novo) → Oficial de Operações (`vOpsFds`)
  → "Adicionar dados e configurar escala" (`vOfAjustes`, antes "Ajustes", cada item abre ao tocar e fica aberto: férias, antiguidade, quem começa, rodízio simples `listaOf`; "Enviar escala pronta" foi tirado a pedido do usuário). "Afastamentos" (férias, licenças, dispensas, curso, missão — todos tiram o oficial da escala; só muda o nome que aparece): botão "+ Acrescentar afastamento" abre o formulário (oficial, tipo, de, até e observação opcional `obs` — ex.: BG nº; também editável na lista, sai no OBS do PDF; `ui.afNovo`); lançar, mudar ou tirar (2 toques) REFAZ SOZINHO a escala já feita
  daquele dia em diante (`qoAposAfast` → `qoRefazer`), sem tocar em "Gerar de novo" (pedido do usuário: "deixe só acrescentar").
- **Escala mensal dos oficiais (gerada)** — página, Servidores › "Gerar a escala dos oficiais" (`qoGerar`,
  `S.serv.geraOf` = ordem de antiguidade, grades, férias/licenças, estado das filas por dia). Regras confirmadas pelo usuário
  (escala assinada de dez/2026): seg–sex uma fila (mais antigo→mais moderno), sáb/dom OUTRA fila (mais moderno→mais antigo),
  continuam de onde pararam; 1 OF DE DIA por dia; folga no dia seguinte; pula férias/licença/folga/Operações; seg–sex quem foi
  pulado entra assim que livre; sáb/dom quem foi pulado só fica com o outro dia do MESMO fim de semana. Oficial de Operações (nos dias marcados em `geraOf.opsDias` (0–6; padrão [6,0] = sáb e dom; chips "Dias com Oficial de Operações" no quadro Oficial de Operações, `qoOpsDia`; dia útil usa a grade do sábado da mesma semana, `qoSabDa`; tirar um dia apaga as escolhas à mão dele de hoje em diante) — antes só
  sáb e dom, um por dia) é AUTOMÁTICO de novo (pedido do usuário, depois de ter sido escolhido): uma grade por fim de semana
  (ALFA/BRAVO troca por fim de semana, 05-06/12/2026 = BRAVO), pula afastado ou OF de Dia no fim de semana; bate com a assinada.
  Caixinha por dia (`vOpsFds`/`qoOps`) para TROCAR por outro livre; a troca fica em `geraOf.fixosOps` ("-" = ninguém) e vale ao gerar de novo. Oficial de Dia segue automático no rodízio do documento (usuário confirmou; sem regra de "véspera de férias"). Sem histórico começa como dez/2026 (`QO_INICIO`). Dono de cada dia em
  `quadroOf.mesDe`: "Gerar de novo" refaz o período do mês; dias de outro mês ficam. Dez/2026 bate com a assinada, menos 26/12
  (assinada: NÓVOA no lugar de SOUZA FRANCO, véspera de férias) e o que vem depois. Período = semanas inteiras seg–dom; dias já prontos antes do
  dia 1º ficam. Tocar no quadradinho muda (`qoMudar` acerta a folga). Trocar o Oficial de Dia à mão abre a caixa "E os dias seguintes?" (`vDepois`): **Continuar a sequência** (quem entrou conta como já tirado e é pulado na vez dele, quem saiu perde a vez — como a assinada em 26/12), **escolher o dia** de quem saiu, ou só aquele dia. Trocas ficam em `geraOf.fixos` {dia:{nome, modo: so|troca|extra}} e valem ao gerar de novo (`qoRefazer`, fila `ja`). Grava em `quadroOf.dias` e `serv.oficiais` (entra na escala). Botão "Baixar PDF da escala de <mês>" (`montarQO`/`qoBaixar`): A4, layout da assinada (uma tabela por semana, duas por página, cores medidas; no fim OBS com férias/licenças do período e as grades ALFA/BRAVO). Ainda NÃO no Python.
- Oficiais (página): **um Oficial de Operações por dia** (escolher outro no quadradinho tira o de antes, `qoMudar` grava `fixosOps`); quem é de Operações num dia **não pode ser Oficial de Dia no dia antes nem no dia seguinte** (geração: `opsOntem`/`podeOps`; quadradinho: `qoConflito` avisa e não muda; caixinha: `qoOpsLivres`). Na planilha e no PDF sai só "OF DE OPERAÇÕES", sem ALFA/BRAVO (`qoTxt` limpa as antigas; pedido do usuário).
- Escala dos oficiais: botão **"🗑 Apagar a escala"** no quadro do mês (2 toques; apaga os mesmos dias que "Gerar de novo" refaz, com `fixos`/`fixosOps`/`estados` deles; tira o OF da escala do dia; "Desfazer" traz de volta; versões do histórico ficam). A aba se chama só **"Servidores"** (pedido do usuário).
- Quadro do mês dos oficiais no celular (≤640px): a semana inteira cabe (tabela fixa, só o sobrenome, siglas `qoAbrev`: EXP, SEÇ, OF, OPS, FOL, FÉR, LIC, com legenda `.qo-leg`); afastando dois dedos aumenta até o tamanho do documento (`QO_ZMAX` 2.2, `ui.qoZoom`, `--z` em `.sv-quadro`; a partir de 1.5 volta o texto inteiro, `.qo-z`), juntando volta; no computador, texto inteiro. Sem dia de Operações marcado (`opsDias` vazio) aparece aviso no quadro Oficial de Operações. No Início, "No expediente" (e "A cargo da seção") dos oficiais fica DENTRO do quadro do Oficial de Dia, um nome por linha, só em tela grande ≥700px — computador, tablet, TV (`.db-ofs-g`; no celular não aparece); Folga, Férias, Licença / afastado e Outros ficam embaixo dos quadros, em linha, no celular e no computador (pedido do usuário).
- Topo da página: "CFAP" e embaixo **"Sistema Automático de Escalas"** (pedido do usuário; texto dentro de `MARCACAO`).
- Textos de explicação (`<p class="hint">`) que só explicavam o funcionamento foram TIRADOS a pedido do usuário (14/12/2026); ficam só avisos, legendas e instruções de conferir. Não volte a pôr explicações longas na tela.
- Aba Alterações: "✕ Apagar" (2 toques, `btApagarImp`) em cada alteração, na tabela do dia e na de todas; "🗑 Apagar todas (N)" (2 toques, `imp-apagar-todas`); "↩ Desfazer" traz de volta (`ui.impAntes`). As do sistema do CFAP (`origem:"sistema"`) não se apagam aqui.
- **Início = painel de 08/12 de volta** (pedido do usuário, 14/12/2026): faixa azul "Painel do CFAP" com Efetivo (anel), Alterações, Oficiais e Monitores; cartão "Auxiliar ao Oficial de Dia" NO LUGAR do cartão Oficiais (`<!--AUXK-->`) e no alto do painel a linha **Oficiais (largo) → Adjunto → Monitores** (`.db-aux-of`, `cartaoOf/cartaoAdj/cartaoMon` em `<!--AUX-->`; celular: Oficiais na largura toda, Adjunto | Monitores embaixo) e depois **Efetivo, Alterações, Auxiliar** (`.db-kpis.db-k3`) (pedido do usuário) (`cartaoOf` em `<!--AUX-->`, `.db-aux-of`; troca pedida pelo usuário em 14/12/2026). Antes era um cartão "Auxiliar ao Oficial de Dia" (só HOJE; o de amanhã saiu a pedido do usuário): só o auxiliar, pelotão e CIA, aviso se tiver alteração — SEM sobreaviso e sem título separado (pedido do usuário; `.db-aux`, entra no lugar de `<!--AUX-->`). Topo sem "N alunos · dados compartilhados" (pedido do usuário; `#estado` só mostra "Somente consulta"/versão pública/modo local); cartões **Oficiais, Monitores e Adjunto** (sem "presentes · todos"; só avisam falta/substituição; Monitores mostra o número IGUAL ao dos Oficiais ("11 / 13" grande = presentes/total da lista do Quadro de Missões da grade, `monTot`; férias e faltas não contam) e embaixo "GU BRAVO/ALFA" (`.db-kpi-nm`; pedido do usuário); Oficiais = "presentes / total" da escala do mês do dia (`ofTot`/`ofFora`: folga, férias, licença/afastado e faltas não contam; ex.: 11 / 15) e embaixo só "OF de Dia: <nome>" e "Operações: <nome>" quando houver (`.db-kpi-nm`, pedido do usuário); no computador (≥1001px) a ordem é Efetivo, Alterações, Oficiais, Adjunto, Monitores (CSS `order`); no celular Monitores vem antes do Adjunto) são botões: tocar abre uma JANELA (`.db-ov`, `ui.dbVer`, `data-act="db-ver"`; no celular sobe de baixo) com **Presentes** (nome + função) e **Não estão** (nome + motivo: folga, férias, licença…, faltou, substituído), botão para a aba completa e "Amanhã"; ✕, tocar fora ou trocar de tela (`setView`) fecha. Monitores numa linha só no computador — não há mais quadro "Escalados hoje" fixo (pedido do usuário); ordem embaixo dos cartões (pedido do usuário): **Companhias** (com anel), **Semana** (cartões), **Alterações · últimos N dias** (N = dias do mês atual, 31 em dezembro, `ND`; gráfico por dia e barras com os 9 tipos do SICFAP — F, LTSP, F.CFAP, AT, DM, FF, FX, DI, DE — só aparecem os tipos que tiveram alteração (pedido do usuário), contando as alterações do período, nomes antigos lidos por `tipoDoTexto`; pedido do usuário; largura inteira, por último). Sem o visual "sala de situação" (`body.db-escuro`/`.dsb` ficaram sem uso). "Precisa de atenção" continua no sino.
- Tela da **Companhia** (`vCompanhia`, toque na companhia no Início; pedido do usuário): cartão "Alterações da <CIA>" DENTRO do painel azul, NO LUGAR do antigo "Alterações hoje" (que saiu, pedido do usuário; `<!--CIAALT-->`; o cartão "Xerifes informados" também saiu a pedido do usuário), só com o número; tocar nele (`data-act="cia-alt"`, `ui.ciaAltAberta`) abre embaixo do painel a lista de todas da companhia, com "Lançar alteração" e "✕ Fechar" (pedido do usuário; lista: hoje, dia a mais e as próximas: aluno, pelotão, motivo, período, "escalado a partir de" `voltaEm`, `.cia-alt`); cada pelotão é um quadro só com o cabeçalho (nome, Aluno de Dia, no CFAP/fora/nº de alterações, xerife); tocar ABRE A TELA DO PELOTÃO `#pelotao` (mesma função `vCompanhia` com `ui.view==="pelotao"`, `ui.pelAberto` guardado em localStorage `cfap-pel`; "‹ <CIA>" volta, botões 21º…25º trocam) com PAINEL AZUL igual ao da companhia (Efetivo hoje com anel, cartão "Alterações do Nº pel" que abre a lista, e na coluna da direita: se o Aluno de Dia for deste pelotão, quadro "Aluno de Dia hoje" (número e nome) EM CIMA e "Xerife hoje" EMBAIXO, `.db-pel-dir`; senão só Xerife hoje; pedido do usuário) e embaixo "Ver alunos (N)" (`data-act="pel-ver"`, `ui.pelVer`) e o campo Xerife hoje (pedido do usuário: abrir uma aba, não só expandir) com todos os alunos do pelotão e a situação (no CFAP / fora hoje / dia a mais / alteração que vai começar), em lista compacta `.db-pel-lista` (3 colunas no computador, 1 no celular — NÃO usar `.tbl`, que vira cartões enormes no celular).
- Negrito com asteriscos (pedido do usuário, SEM botão): `*palavra*` em QUALQUER campo do quadro "Documento da escala" (cabeçalho, título, turma, escalante, quem assina, cargo) sai em negrito; nas células da grade com `*…*` o resto sai normal e a palavra em negrito (`RX_NEG`, `htmlNegCel` no editor, `pdfCelNeg` no PDF, `semNeg` tira as estrelas onde não há negrito). O negrito já aparece DENTRO do campo ao digitar (`.neg-cx`: camada `.neg-ver` por trás do campo transparente, negrito por sombra para não mudar a largura; `negVer`/`negIniciar` chamado no `render`). Ao editar a célula no editor, os asteriscos aparecem para mudar.
- **Modelos usados** (pedido do usuário, 16/12/2026; página, embaixo do editor da escala, `vModelosDoc`): guarda sozinho os 5 últimos formatos de documento usados (`registrarModelo` ao baixar o PDF ou marcar como publicada; `S.cfg.modelosDoc` [{f: formatoDoc, modelo, de, em}], sem repetir). "Usar neste dia" (`mod-usar`) põe o formato na escala do dia (guarda `textosDia`; os alunos continuam os escalados do dia, cada um na sua função) e salva como qualquer edição (desfazer funciona); ✕ tira da lista (2 toques). Ainda NÃO no Python.
- **Modelos das escalas assinadas** (pedido do usuário, 16/12/2026: "igualmente esses modelos, sem mudar nada"): `MODELOS_FIXOS` na página, sempre no alto de "Modelos usados" (só dia útil), não saem nem contam nos 5: **"Com estande"** (igual à assinada de 16/12: turma "6º AO 30º PELOTÕES (EXCETO: …)", quadro azul "INSTRUÇÃO DE ARMAMENTO E TIRO POLICIAL - ESTANDE" depois dos balizadores com PELOTÕES | LOCAL | OFICIAL DE SEGURANÇA | HORÁRIO (larguras 2,1,1,1), UNIFORME e EQUIPAMENTO) e **"Sem estande" = o PADRÃO** (assinada de 10/12; pedido do usuário 16/12/2026: `f:{}`, pill "Padrão"; o padrão do dia útil passou a ter UMA linha de turma "06H45MIN ÀS 19H00\n(PARQUE DA CIDADE)" e `TXT.aux` igual às assinadas — no Python `configurar_inicial.py` ainda tem a linha "APRESENTAÇÃO…" e "Circunstancial"). Os dois com uma linha só de turma e o texto do Auxiliar das assinadas (`TXT_ASS`: "Circustancial", "às 07h00"). Os pelotões escritos no estande saem da escala do dia (`pelDoDoc`) — mudar a linha do estande a cada dia. `registrarModelo` não guarda de novo um formato igual a um fixo. Cada modelo (fixo ou usado) mostra a folha em MINIATURA com os alunos do dia (`miniModelo`, `.mod-mini`, pedido do usuário "coloque ela à vista em mini"); tocar na miniatura aumenta na largura toda, tocar de novo diminui (`mod-ver`, sem refazer a tela). **Última edição** sempre no alto da lista (pedido do usuário "colocar sempre a última com a última edição"): `edSalvar` → `guardarUltimoModelo` grava `S.cfg.modeloUltimo` {f, modelo, de, em} (só se mudou); mostra escala e hora, "Usar neste dia" (`data-ultimo`), não sai nem conta nos 5. O botão "Voltar ao padrão" fica ACIMA de "Modelos usados" (pedido do usuário). Ainda NÃO no Python.
- **Folha ENXUTA = padrão do PDF** (pedido do usuário e do capitão, 22/12/2026; página `folhaEnxuta`, `estruturaEnxuta`, `htmlEnxuta`, `montarPDFEnxuta`): mesma escala e mesmos textos da atual, reorganizados — moldura, título vermelho, topo em quadros cinza (DATA grande em PRETO, Turma·Horário com o horário numa caixinha, Oficial de Dia, Adjunto, Auxiliar, Sobreaviso, Pelotões), Dispositivo DENTRO do primeiro quadro, ao lado de PELOTÕES (rótulo "ORGANIZAÇÃO DA TROPA", fundo amarelo, letra vermelha; pedido do usuário 22/12/2026; `disp:true` em `X.info`), cada parte com faixa de título nas cores da atual (Balizadores cinza, estande azul, Aluno de Dia vermelho, Missão azul-claro, Manutenção vermelho) e o horário numa caixinha branca na faixa; BALIZADORES num título só (8 nomes em 2 colunas); Missão com um título "ALUNOS ESCALADOS"; Manutenção numa faixa só; OBS em amarelo; atribuições (texto original) pequenas em 2 colunas; Escalante num quadro; assinatura embaixo da moldura (o meio fica para a assinatura eletrônica). Sai de `montarGrade`, então edições do editor aparecem nela; parte acrescentada (estande) vira faixa com a coluna HORÁRIO na caixinha. **Edita direto na folha enxuta** (pedido do usuário, 22/12/2026): tocar numa parte (`data-g` = "linha,célula" da grade) abre o menu ali mesmo (`exAbrir`/`exItens`/`exAcao`, `#ex-menu`): caixa para escrever, Trocar aluno, linhas/colunas/juntar nas partes acrescentadas, cor da faixa, subir/descer, parte nova, guardar, tirar/apagar parte, desfazer; usa as mesmas `acoesEd` do editor antigo com uma "célula de mentira" (`exTd`). Barra com Desfazer/Refazer/+ Parte nova/Vale (também no celular); "Tirado da folha" traz de volta (`ex-voltar`). A folha ANTIGA saiu do topo: fica só embaixo, em Modelos ("Folha antiga · Usar esta folha", `S.cfg.folha="atual"`, que volta ao editor antigo; de lá "Folha enxuta" volta). Miniaturas dos modelos saem na folha em uso. **"Cor e letra"** no menu da folha enxuta (pedido do usuário): cor do fundo, cor da letra, negrito, itálico, letra maior/menor, alinhar, limpar — grava em `doc.estilos[chave]` (mesmo lugar da folha antiga); tamanho na enxuta é um FATOR próprio `estilos[k].ex` (±0,15, sobre o tamanho normal da parte); só vale o que foi mudado à mão (`exEst`, tela `exCss`, PDF `ES`/`exPdfEst`). Partes com cor: topo (oficial, adjunto, auxiliar, turma, pelotões), balizadores, Aluno de Dia, Missão, pelotões da manutenção, partes acrescentadas e escalante (`data-f`). O menu continua aberto depois de cada mudança e quando a tela é refeita (`exDepoisRender`). Dois dedos sobre a folha aumentam SÓ a folha (`exPinca`, `ui.exZoom`, `exAjustar` com `transform: scale` dentro de `.ex-tam`; `.ex-zoom` com `touch-action:pan-x pan-y`), o menu fica do tamanho normal e parado — igual à folha antiga (pedido do usuário: com zoom do navegador o menu ficava gigante). Texto escrito nas partes acrescentadas sai NORMAL (pedido do usuário, 22/12/2026): negrito só pelo menu (Cor e letra › Negrito) ou entre *asteriscos* (só aquela parte; PDF: `negTxt` → `pdfCelNeg`). Divisas das partes em linha mais forte, mas não muito (tela 1,3px #333, PDF `GROSSA` 0,32; 2px/0,5 ficou forte demais); títulos das partes 12px/fs(8.6); título da escala 20px/fs(14); cabeçalho 12,5px (brasões 76px) / fs(9.8) (pedido do usuário). Não mude cores/tamanhos sem o usuário pedir. Ainda NÃO no Python.
- `gerar_dia` reserva os sobreavisos de ontem para a própria função (outra função não pode pegá-los antes).
- **A página verde também roda no Django** (app `pagina`): `/` entrega `pagina-online/escala.html` com a ponte
  `static/pagina/ponte.js` (imita `window.claude.use` db/user/artifact; dados em `pagina.DocPagina`, link público em `/publico/`).
  Bibliotecas e fontes ficam em `static/pagina/libs` e `fontes.css` (os endereços cdnjs/Google são trocados ao entregar).
  Cores do brasão do CFAP em `static/pagina/tema-cfap.css` (vale para a página e para o sistema completo, agora em `/painel/`).
  Mudou a página no claude.ai? Copie a versão nova para `pagina-online/escala.html` e o site passa a usá-la.
