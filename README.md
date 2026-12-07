# Meu Porteiro

Sistema para portarias de prédios que substitui o caderno de encomendas: o porteiro registra a chegada, o sistema gera um código de retirada de 4 dígitos, e a entrega é confirmada pelo código, deixando um histórico de quem levou cada encomenda.

> **Status:** em desenvolvimento. Não use em produção ainda: faltam, entre outras coisas, as permissões por papel em todas as rotas e o limite de tentativas de login.

## Como funciona

1. O porteiro registra a chegada da encomenda (apartamento, destinatário e transportadora).
2. O sistema gera um código de 4 dígitos, único entre as encomendas abertas do prédio.
3. O morador informa o código na portaria.
4. O porteiro confere os dados e confirma a retirada, que fica registrada com data, hora, porteiro e quem retirou.

Cada condomínio só enxerga os próprios dados.

## Tecnologias

Python, FastAPI, SQLAlchemy, Alembic, Pydantic, SQLite (PostgreSQL previsto), JWT e Argon2 para autenticação, e pytest.

## Como rodar o projeto

Pré-requisitos: **Python 3.10 ou superior** (desenvolvido com 3.14) e **Git**. Os comandos são para o PowerShell do Windows; no Linux ou macOS, veja as observações.

### 1. Baixe o projeto

```powershell
git clone https://github.com/AgamedesR/meu-porteiro.git
cd meu-porteiro
```

### 2. Crie e ative o ambiente virtual

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

Se o PowerShell bloquear o script, rode antes `Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned`.
No Linux ou macOS: `source .venv/bin/activate`.

### 3. Instale as dependências

```powershell
pip install -r requirements.txt
```

### 4. Configure o `.env`

```powershell
Copy-Item .env.example .env
```

Gere uma chave secreta e cole no `.env`, no lugar de `SECRET_KEY`:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

O `.env` guarda segredos e **não vai para o Git**. No Linux ou macOS, use `cp .env.example .env`.

### 5. Crie o banco de dados

```powershell
alembic upgrade head
```

### 6. Crie o administrador

```powershell
python -m app.cli criar-admin --nome "Seu Nome" --login seu.login
```

O comando pede a senha (mínimo de 8 caracteres) sem mostrá-la na tela.

### 7. Suba o servidor

```powershell
uvicorn app.main:app --reload
```

Abra http://127.0.0.1:8000/docs. Clique em **Authorize**, entre com o administrador e cadastre o primeiro condomínio em `POST /condominios`.

### Rodar os testes

```powershell
python -m pytest -v
```

Os testes usam um banco em memória e não mexem no seu `meu_porteiro.db`.

## Estrutura

```
meu-porteiro/
├── alembic/            migrações do banco
├── app/
│   ├── models/         tabelas (SQLAlchemy)
│   ├── schemas/        validação de entrada e saída (Pydantic)
│   ├── services/       regras de negócio
│   ├── routers/        rotas HTTP
│   ├── cli.py          comandos de administração
│   ├── config.py       configurações lidas do .env
│   ├── db.py           conexão com o banco
│   ├── dependencias.py quem está chamando (login)
│   ├── exceptions.py   erros de regra de negócio
│   ├── main.py         ponto de entrada da API
│   └── seguranca.py    senhas e tokens
├── tests/              testes automatizados
├── .env.example        modelo do arquivo de configuração
└── requirements.txt    dependências
```

Cada rota segue o caminho `router → service → model`: o router recebe a requisição, o service aplica as regras e o model fala com o banco.

## Comandos úteis

| Para quê | Comando |
|---|---|
| Gerar uma migração depois de mudar um modelo | `alembic revision --autogenerate -m "descrição"` |
| Aplicar as migrações | `alembic upgrade head` |
| Desfazer a última migração | `alembic downgrade -1` |
| Ver a versão do banco | `alembic current` |

## Roteiro

- [x] Condomínios, unidades, moradores e usuários
- [x] Registro de encomendas com código de retirada
- [x] Conferência e confirmação da retirada
- [x] Login com token JWT
- [ ] Permissões por papel (administrador, síndico e porteiro) em todas as rotas
- [ ] Limite de tentativas de login e de código
- [ ] Tela do porteiro (PWA)
- [ ] Aviso aos moradores (WhatsApp)
- [ ] Relatório em PDF
- [ ] PostgreSQL, Docker e deploy
- [ ] Leitura da etiqueta por OCR