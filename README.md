# NexPlay

Sistema de recomendação de jogos. Uma API REST recebe as avaliações dos usuários e devolve recomendações calculadas por similaridade de conteúdo (gênero e tags dos jogos), com ajuste pelo perfil de cada usuário. Uma tela web simples consome a API.

Este repositório é o trabalho de DevOps da disciplina: o foco está em versionamento, testes, pipeline, imagem Docker, implantação e observabilidade.

## Integrantes

| Nome | GitHub | Atuação |
|---|---|---|
| Luís Eduardo Santos Trindade | [@LuisEduardoTrSa](https://github.com/LuisEduardoTrSa) | Desenvolvimento, commits e abertura dos pull requests |
| João Pedro Ferreira de Araújo | [PENDENTE: usuário do GitHub do João] | Revisão e merge dos pull requests |

## Tecnologias

| Área | Tecnologia |
|---|---|
| Linguagem | Python 3.14 |
| API | FastAPI e Uvicorn |
| Recomendação | pandas e scikit-learn (similaridade do cosseno) |
| Banco de dados | SQLite |
| Tela | HTML, CSS e JavaScript puro |
| Testes | pytest |
| Container | Docker e Docker Compose |
| CI/CD | GitHub Actions |
| Registro de imagens | GitHub Container Registry (GHCR) |
| Segurança | pip-audit e Trivy |

## Requisitos de infraestrutura

- Para rodar com Docker: Docker com Compose, cerca de 1 GB de disco para a imagem e a porta 8000 livre.
- Para rodar sem Docker: Python 3.14.
- Não há serviço externo. O banco é um arquivo SQLite, criado na primeira execução a partir de `database/schema.sql`.

## Como executar

### Com Docker, usando a imagem publicada

```bash
docker compose pull
docker compose up -d --no-build --wait
curl http://localhost:8000/health
```

### Com Docker, construindo a imagem local

```bash
docker compose up -d --build --wait
```

### Sem Docker

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn api:app --app-dir backend --port 8000 --no-access-log
```

No Linux e no macOS, a ativação é `source .venv/bin/activate`.

Com a aplicação no ar:

- Tela: http://localhost:8000
- Documentação interativa da API (Swagger): http://localhost:8000/docs

## Como testar a API

- Pelo Swagger, em `/docs`, que permite executar cada endpoint no navegador.
- Pelo arquivo `requisicoes.http`, com exemplos prontos, incluindo casos de erro.
- Por linha de comando:

```bash
curl http://localhost:8000/health
curl http://localhost:8000/api/jogos?genero=RPG
curl "http://localhost:8000/api/usuarios/1/recomendacoes?limite=3"
curl -X POST http://localhost:8000/api/usuarios/1/avaliacoes -H "Content-Type: application/json" -d "{\"jogo_id\": 14, \"nota\": 4.5}"
```

### Endpoints

| Método | Caminho | Descrição |
|---|---|---|
| GET | `/health` | Estado da aplicação e do banco |
| GET | `/api/jogos?genero=` | Lista o catálogo, com filtro opcional por gênero |
| GET | `/api/generos` | Lista os gêneros do catálogo (a partir da versão 1.1.0) |
| GET | `/api/usuarios` | Lista os usuários |
| GET | `/api/usuarios/{id}/avaliacoes` | Histórico de avaliações do usuário |
| POST | `/api/usuarios/{id}/avaliacoes` | Avalia um jogo, com nota de 0 a 5 |
| DELETE | `/api/usuarios/{id}/avaliacoes/{jogo_id}` | Remove uma avaliação |
| GET | `/api/usuarios/{id}/recomendacoes?limite=&genero=` | Recomendações, até 10 requisições por hora por usuário |

Respostas de erro: `404` para usuário, jogo ou avaliação inexistente; `422` para dados inválidos; `429` quando o limite por hora é atingido; `500` com a mensagem genérica "Erro interno." para falhas inesperadas.

## Variáveis de ambiente

Todas são opcionais. O modelo está em `.env.example`; nenhum valor é secreto.

| Variável | Padrão | Usada por | Descrição |
|---|---|---|---|
| `DATABASE_PATH` | `database/sistema.db` (na imagem: `/dados/nexplay.db`) | Aplicação | Caminho do arquivo SQLite |
| `LOG_LEVEL` | `INFO` | Aplicação | Nível mínimo dos logs |
| `APP_VERSION` | `dev` (na imagem: a versão do build) | Aplicação | Versão informada no `/health` e nos logs |
| `IMAGE_NAME` | `ghcr.io/luiseduardotrsa/nexplay` | Compose | Imagem a executar |
| `IMAGE_TAG` | `latest` | Compose | Versão da imagem a executar |
| `PORT` | `8000` | Compose | Porta publicada na máquina |

## Estratégia de branches

O projeto usa GitHub Flow:

- A `main` é a branch estável. Tudo o que está nela passou pelo pipeline.
- Cada mudança é feita em uma branch curta, criada a partir da `main`, com prefixo pelo tipo: `feat/`, `fix/`, `refactor/`, `test/`, `ci/`, `docs/` ou `chore/`.
- A branch volta para a `main` por pull request, com revisão do outro integrante e pipeline aprovado.
- Os commits seguem o padrão Conventional Commits (`feat:`, `fix:`, `refactor:`, `test:`, `build:`, `ci:`, `docs:`, `chore:`).
- As versões são marcadas com tags semânticas (`v1.0.0`, `v1.1.0`).

O modelo de pull request está em `.github/pull_request_template.md`.

## Pipeline de CI/CD

O workflow `.github/workflows/ci.yml` roda em todo pull request, em push na `main` e em tags `v*`.

```mermaid
flowchart TD
    A[Pull request, push na main ou tag v*] --> B[Checkout do código]
    B --> C[Preparar o Python e instalar dependências]
    C --> D[Validar o código e o Compose]
    D --> E[Rodar os testes com pytest]
    E --> F[Verificar dependências com pip-audit]
    F --> G[Construir a imagem Docker]
    G --> H[Analisar a imagem com o Trivy]
    H --> I[Teste de fumaça no /health]
    I --> J{Push na main ou tag?}
    J -- Sim --> K[Publicar a imagem no GHCR]
    J -- Não --> L[Fim, sem publicar]
    E -. falha .-> X[Pipeline interrompido]
    F -. falha .-> X
    H -. falha .-> X
    I -. falha .-> X
```

São dois jobs. O segundo só começa se o primeiro passar.

| Job | Etapa | Quando bloqueia |
|---|---|---|
| Validação, testes e dependências | Validar o código e o Compose | Erro de sintaxe no Python ou no `docker-compose.yml` |
| | Rodar os testes | Qualquer teste falhando |
| | Verificar dependências vulneráveis | Qualquer vulnerabilidade conhecida no `requirements.txt` |
| Imagem Docker, fumaça e publicação | Construir a imagem Docker | Falha no build |
| | Analisar a imagem com o Trivy | Vulnerabilidade crítica que já tenha correção |
| | Teste de fumaça no `/health` | Resposta diferente de `"status":"ok"` ou versão errada |
| | Publicar no GHCR | Só roda em push na `main` ou em tag, se tudo acima passar |

O resumo dos testes aparece na página de cada execução, e o relatório completo fica como artefato `resultado-testes`.

## Testes

```bash
pip install -r requirements-dev.txt
pytest
```

São 49 casos, em dois arquivos:

| Arquivo | Casos | O que cobre |
|---|---|---|
| `tests/test_recommendation_engine.py` | 24 | Ranking completo por usuário e por gênero, comparado com um registro do comportamento original; formato do retorno; limite; usuário sem avaliações; notas baixas; limite de requisições por hora |
| `tests/test_api.py` | 25 | `/health` (200 e 503), catálogo, gêneros, usuários, avaliações, recomendações e os erros 404, 422, 429 e 500 |

Cada teste cria um banco SQLite temporário a partir do `schema.sql`. Nenhum depende de rede, de serviço externo nem da ordem de execução.

## Construção e localização do artefato

O artefato do projeto é a imagem Docker, construída pelo pipeline e publicada no GHCR:

- Endereço: `ghcr.io/luiseduardotrsa/nexplay`
- Página do pacote: https://github.com/LuisEduardoTrSa/nexplay/pkgs/container/nexplay
- A imagem é pública e pode ser baixada sem login.

| Tag | Quando é publicada |
|---|---|
| `sha-<7 dígitos do commit>` | Em todo push na `main` e em toda tag |
| `<versão>`, por exemplo `1.1.0` | Quando a tag do Git é `v<versão>` |
| `latest` | Junto com a versão mais recente |

Versões disponíveis: `1.0.0` e `1.1.0`.

```bash
docker pull ghcr.io/luiseduardotrsa/nexplay:1.1.0
```

Para construir localmente: `docker build --build-arg APP_VERSION=local -t nexplay:local .`

## Implantação, atualização e rollback

A implantação é feita com o Compose, usando a imagem do GHCR escolhida por `IMAGE_TAG`, sem build local:

```bash
IMAGE_TAG=1.0.0 docker compose up -d --no-build --wait
curl http://localhost:8000/health
```

- Atualizar: o mesmo comando com `IMAGE_TAG=1.1.0`.
- Rollback: o mesmo comando com a tag anterior.
- Em cada troca, o `/health` mostra a versão em execução no campo `versao`.

O banco fica no volume `dados` e sobrevive às trocas de versão. O rollback troca o código, não os dados.

O passo a passo testado, com os comandos para PowerShell, os resultados e o impacto de mudanças no banco durante o rollback, está em [docs/IMPLANTACAO.md](docs/IMPLANTACAO.md).

## Segurança

| Prática | Onde | Como contribui |
|---|---|---|
| Nenhum segredo no repositório | `.gitignore`, `.env.example` | O `.env` não é versionado, e a aplicação não precisa de nenhuma credencial |
| Permissões mínimas no pipeline | `ci.yml` | O padrão é só leitura do código; apenas o job da imagem pode escrever pacotes, com o `GITHUB_TOKEN` temporário da execução |
| Dependências com versão fixa | `requirements.txt`, `Dockerfile` | O que foi testado é o que vai para a imagem; uma versão nova não entra sem um commit |
| Verificação de dependências | `pip-audit` no pipeline | Bloqueia a entrega se uma biblioteca tiver vulnerabilidade conhecida |
| Análise da imagem | Trivy no pipeline | Bloqueia vulnerabilidade crítica com correção disponível, inclusive em pacotes do sistema |
| Usuário sem privilégios | `Dockerfile` | O processo roda como `nexplay`, não como root, o que limita o estrago de uma invasão |
| Imagem enxuta | `Dockerfile`, `.dockerignore` | Só entram o código, o schema e as dependências; o `pip` é removido da imagem final |
| Entrada validada | `backend/api.py` | Notas, limites e identificadores inválidos são recusados com 422 ou 404; as consultas SQL usam parâmetros |
| Erros sem detalhes internos | `backend/api.py` | O cliente recebe "Erro interno."; o rastro fica só no log |
| Limite de requisições | Motor de recomendação | Até 10 recomendações por hora por usuário |
| Revisão por pull request | GitHub | As mudanças chegam à `main` por pull request, com o pipeline rodando em cada um |

## Logs e monitoramento

- **Logs:** uma linha JSON por evento, na saída padrão. Registram a inicialização (versão e caminho do banco), cada requisição (método, caminho, status e duração) e os erros, com o rastro completo. A query string e o corpo das requisições não são registrados.
- **Como ler:** `docker compose logs -f api`.
- **Saúde:** `GET /health` consulta o banco. Devolve `200` com `"status":"ok"`, a quantidade de jogos e a versão, ou `503` quando o banco não responde.
- **Healthcheck do container:** o Docker chama o `/health` periodicamente; `docker compose ps` mostra `healthy` ou `unhealthy`.
- **Reinício automático:** o Compose reinicia o container se o processo cair.

O roteiro para simular uma falha e identificá-la pelo `/health` e pelos logs está em [docs/SIMULACAO_FALHA.md](docs/SIMULACAO_FALHA.md).

## Execuções do pipeline

| Situação | Execução |
|---|---|
| Sucesso em pull request | https://github.com/LuisEduardoTrSa/nexplay/actions/runs/49663571577 |
| Sucesso na `main`, com a primeira publicação no GHCR | https://github.com/LuisEduardoTrSa/nexplay/actions/runs/49666061843 |
| **Falha** em pull request (teste de regra de negócio) | https://github.com/LuisEduardoTrSa/nexplay/actions/runs/49666232675 |
| Sucesso no mesmo pull request, após a correção | https://github.com/LuisEduardoTrSa/nexplay/actions/runs/49666699335 |
| Sucesso na tag `v1.0.0`, publicando a versão 1.0.0 | https://github.com/LuisEduardoTrSa/nexplay/actions/runs/49668190352 |
| Sucesso na tag `v1.1.0`, publicando a versão 1.1.0 | https://github.com/LuisEduardoTrSa/nexplay/actions/runs/49668843999 |

A falha e a correção estão descritas em [docs/FALHA_CONTROLADA.md](docs/FALHA_CONTROLADA.md).

## Documentos

| Documento | Conteúdo |
|---|---|
| [docs/IMPLANTACAO.md](docs/IMPLANTACAO.md) | Implantação, atualização e rollback |
| [docs/FALHA_CONTROLADA.md](docs/FALHA_CONTROLADA.md) | Falha controlada do pipeline e correção |
| [docs/SIMULACAO_FALHA.md](docs/SIMULACAO_FALHA.md) | Simulação de falha após a implantação |
