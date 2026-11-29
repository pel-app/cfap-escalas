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

## Perfis de acesso

| Perfil | Pode |
|---|---|
| **Comando** | Ver tudo: painel, escala, monitores, alunos, material, relatório, registro e ficha de cada aluno. **Não altera nada.** |
| **Administrador** | Tudo, inclusive gerar escala, Cadastros e criar usuários. Não consegue se tornar superusuário. |
| **Monitor** | Marcar presença, registrar impedimentos, ajustar e substituir na escala, registrar cautela. |
| **Reserva de material** | Registrar cautela e devolução. |

O perfil é escolhido em Cadastros > Usuários > Grupos. As regras ficam em `core/permissoes.py`.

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
