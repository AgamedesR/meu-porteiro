# Meu Porteiro

Sistema para portarias de prédios que substitui o caderno de encomendas: o porteiro registra a chegada, o sistema gera um código de retirada de 4 dígitos, e a entrega é confirmada pelo código, deixando um histórico de quais encomendas chegaram, quem as levou e qual porteiro entregou.

> **Status:** em desenvolvimento. O backend (API, banco, autenticação e permissões) está completo e testado, mas ainda não há tela nem aviso aos moradores. **Não coloque na internet** antes de cumprir a lista de "Antes de ir para produção".

## Como funciona

1. O porteiro registra a chegada da encomenda (apartamento, destinatário e transportadora).
2. O sistema gera um código de 4 dígitos, único entre as encomendas abertas do prédio.
3. O morador informa o código na portaria.
4. O porteiro confere os dados (apartamento, destinatário e moradores) e confirma a retirada, que fica registrada com data, hora, porteiro e quem retirou.

Cada condomínio só enxerga os próprios dados.

## Papéis e permissões

| Papel | Quem é | Condomínio |
|---|---|---|
| `admin` | Dono da plataforma | Nenhum (atua em qualquer prédio) |
| `sindico` | Administra um prédio | Um |
| `porteiro` | Opera a portaria | Um |

| Ação | admin | síndico | porteiro |
|---|---|---|---|
| Criar e listar condomínios | ✔ | — | — |
| Criar síndicos | ✔ | — | — |
| Criar porteiros | ✔ | ✔ | — |
| Listar usuários e ligar/desligar o acesso | ✔ | ✔ (síndicos só pelo admin) | — |
| Cadastrar unidades e moradores | ✔ | ✔ | — |
| Ligar/desligar o cadastro de moradores | ✔ | ✔ | — |
| Listar unidades | ✔ | ✔ | ✔ |
| Listar moradores (com telefone) | ✔ | ✔ | — |
| Listar moradores da unidade (só nome) | ✔ | ✔ | ✔ |
| Listar encomendas | ✔ | ✔ | ✔ |
| Registrar, conferir e retirar encomendas | — | — | ✔ |

O síndico e o porteiro só atuam no próprio prédio. Um prédio de outro responde `404`, igual a um prédio que não existe.

## Rotas principais

Todas, exceto o login, exigem o token (`Authorization: Bearer <token>`). A documentação interativa fica em `/docs`.

| Método e rota | O que faz |
|---|---|
| `POST /auth/login` | Entra com login e senha e devolve o token |
| `GET /auth/eu` | Mostra o dono do token |
| `POST` e `GET /condominios` | Cadastra e lista condomínios |
| `POST` e `GET /condominios/{id}/usuarios` | Cadastra e lista usuários |
| `PATCH /condominios/{id}/usuarios/{usuario_id}` | Liga ou desliga o acesso |
| `POST` e `GET /condominios/{id}/unidades` | Cadastra e lista unidades |
| `GET /condominios/{id}/unidades/{unidade_id}/moradores` | Moradores da unidade, só com nome |
| `POST` e `GET /condominios/{id}/moradores` | Cadastra e lista moradores |
| `PATCH /condominios/{id}/moradores/{morador_id}` | Liga ou desliga o cadastro |
| `POST` e `GET /condominios/{id}/encomendas` | Registra e lista encomendas |
| `GET /condominios/{id}/encomendas/codigo/{codigo}` | Confere a encomenda de um código |
| `POST /condominios/{id}/encomendas/codigo/{codigo}/retirada` | Confirma a retirada |
| `POST /condominios/{id}/encomendas/{encomenda_id}/avisos` | Reenvia o aviso aos moradores |

## Tecnologias

Python, FastAPI, SQLAlchemy, Alembic, Pydantic, SQLite (PostgreSQL previsto), JWT (PyJWT), Argon2 (pwdlib) e pytest.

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

Gere uma chave secreta e cole no `.env`, no lugar do valor de `SECRET_KEY`:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

| Variável | Para quê |
|---|---|
| `DATABASE_URL` | Onde fica o banco (padrão: um arquivo SQLite) |
| `SECRET_KEY` | Assina os tokens de login. Mínimo de 32 caracteres, e o sistema não inicia sem ela |
| `TOKEN_EXPIRA_EM_MINUTOS` | Duração do login (padrão: 480, um turno de 8 horas) |
| `SIMULADOR_ATIVO` | Só para desenvolvimento: finge o envio de WhatsApp e liga a caixa de entrada simulada. Em produção, deixe false. |
| `WHATSAPP_GATEWAY_URL` | Endereço e senha do gateway de WhatsApp; vazio = sem gateway |
| `WHATSAPP_GATEWAY_TOKEN` | Endereço e senha do gateway de WhatsApp; vazio = sem gateway |

O `.env` guarda segredos e **não vai para o Git**. No Linux ou macOS, use `cp .env.example .env`.

### 5. Crie o banco de dados

```powershell
alembic upgrade head
```

### 6. Crie o administrador

```powershell
python -m app.cli criar-admin --nome "Seu Nome" --login seu.login
```

O comando pede a senha (mínimo de 8 caracteres) sem mostrá-la na tela. Administradores só nascem aqui, nunca pela API.

### 7. Suba o servidor

```powershell
uvicorn app.main:app --reload
```

Abra http://127.0.0.1:8000/docs.

## Primeiros passos no `/docs`

1. Clique em **Authorize** e entre com o administrador.
2. Cadastre o prédio em `POST /condominios`.
3. Cadastre o síndico em `POST /condominios/{id}/usuarios`, com `papel: "sindico"`.
4. Faça **Logout** e entre como o síndico. Cadastre o porteiro (`papel: "porteiro"`), as unidades e os moradores.
5. Entre como o porteiro. Registre uma encomenda, confira pelo código e confirme a retirada.

## Rodar os testes

```powershell
python -m pytest -v
```

Os testes usam um banco em memória e não mexem no seu `meu_porteiro.db`. Levam alguns segundos porque o hash de senha (Argon2) é lento de propósito.

## Segurança

- **Senhas** guardadas só como hash Argon2, com sal. Nem o hash sai da API.
- **Login** devolve um token JWT assinado, com validade de um turno. O sistema relê o usuário a cada chamada, então desativar alguém vale na hora.
- **A identidade vem do token**, nunca do corpo da requisição: o porteiro registrado em cada retirada é sempre quem estava logado.
- **Isolamento entre prédios**: papel e condomínio são conferidos em toda rota, e um prédio alheio responde igual a um inexistente.
- **Limite de tentativas** de login (por login) e de códigos de retirada (por porteiro), com resposta `429`.
- **Mensagens e comportamentos iguais** para login inexistente e senha errada, para não revelar quais logins existem.
- **Mínimo necessário**: o porteiro vê os moradores por unidade, só com nome, sem telefone.
- **Desativar em vez de apagar**, para o histórico de entregas nunca se perder.
- **Horários** gravados e devolvidos em UTC.
- **O Código de Retirada** só é conhecido pelo morador (chega por mensagem) e nunca é devolvido pela API.

## Estrutura

```
meu-porteiro/
├── alembic/             migrações do banco
├── app/
│   ├── models/          tabelas (SQLAlchemy)
│   ├── schemas/         validação de entrada e saída (Pydantic)
│   ├── services/        regras de negócio (inclui o limite de tentativas)
│   ├── routers/         rotas HTTP
│   ├── cli.py           comandos de administração
│   ├── config.py        configurações lidas do .env
│   ├── db.py            conexão com o banco
│   ├── dependencias.py  quem está logado e o que pode fazer
│   ├── exceptions.py    erros de regra de negócio
│   ├── main.py          ponto de entrada da API
│   ├── seguranca.py     senhas e tokens
│   └── tempo.py         horários em UTC
├── tests/               testes automatizados
├── .env.example         modelo do arquivo de configuração
└── requirements.txt     dependências
```

Cada rota segue o caminho `router → service → model`: o router recebe a requisição e confere quem pode chamá-la, o service aplica as regras de negócio, e o model fala com o banco.

## Comandos úteis

| Para quê | Comando |
|---|---|
| Criar um administrador | `python -m app.cli criar-admin --nome "Nome" --login login` |
| Gerar uma migração depois de mudar um modelo | `alembic revision --autogenerate -m "descrição"` |
| Aplicar as migrações | `alembic upgrade head` |
| Desfazer a última migração | `alembic downgrade -1` |
| Ver a versão do banco | `alembic current` |

## Antes de ir para produção

- [ ] HTTPS (senhas e tokens não podem trafegar em texto)
- [ ] PostgreSQL no lugar do SQLite, com backup
- [ ] Limite de tentativas **por IP**, em um proxy (hoje o limite é por login e por porteiro)
- [ ] `SECRET_KEY` própria e administrador criado no servidor, com senha forte
- [ ] LGPD: termo de consentimento dos moradores, política de privacidade e prazo de guarda dos dados
- [ ] Aviso aos moradores (hoje o sistema não avisa ninguém)

## Roteiro

- ✅ Condomínios, unidades, moradores e usuários
- ✅ Registro de encomendas com código de retirada
- ✅ Conferência e confirmação da retirada (em uma única transação)
- ✅ Login com token JWT
- ✅ Permissões por papel (administrador, síndico e porteiro)
- ✅ Limite de tentativas de login e de código
- ✅ Desativar usuários e moradores
- ✅ Horários em UTC
- ✅ Mockups da tela do porteiro e validação no prédio
- ❌ Tela do porteiro (PWA)
- ✅ Aviso aos moradores (Simulado)
- ✅ Reenvio do aviso aos moradores
- ❌ Aviso aos moradores (Whatsapp)
- ❌ Relatório em PDF
- ❌ PostgreSQL, Docker e deploy
- ❌ Leitura da etiqueta por OCR