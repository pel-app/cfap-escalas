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

## Como rodar no seu computador

```bash
# 1. Criar o ambiente virtual e instalar o Django
python -m venv .venv
source .venv/bin/activate          # no Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 2. Criar o banco de dados
python manage.py migrate
python manage.py configurar_inicial   # cria funções da escala, tipos de material e perfis de acesso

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
