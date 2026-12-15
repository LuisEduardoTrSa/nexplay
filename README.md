# NexPlay

Sistema de recomendação de jogos: API REST em Python (FastAPI) sobre um banco SQLite, com uma tela web simples.

## Como executar

Requer Python 3.14.

```bash
python -m venv .venv
.venv\Scripts\activate        # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
uvicorn api:app --app-dir backend --port 8000
```

- Tela: http://localhost:8000
- Documentação interativa da API (Swagger): http://localhost:8000/docs

O banco é criado na primeira execução a partir de `database/schema.sql`.

## Executar com Docker

Requer Docker com Compose.

```bash
docker compose up -d --build
docker compose ps
curl http://localhost:8000/health
```

- A imagem usa `python:3.14.7-slim`, roda com usuário sem privilégios e tem verificação de saúde pelo `/health`.
- O banco fica no volume `dados`, criado a partir de `database/schema.sql` na primeira subida, e sobrevive à troca do container.
- `IMAGE_NAME`, `IMAGE_TAG` e `PORT` escolhem a imagem, a versão e a porta. Copie `.env.example` para `.env` para alterá-los.
- Para apagar tudo, inclusive os dados: `docker compose down -v`.

## Pipeline de CI/CD

O workflow `.github/workflows/ci.yml` roda em todo pull request, em push na `main` e em tags `v*`.

| Etapa | O que faz | Quando bloqueia |
|---|---|---|
| Validação | Compila o código Python e valida o `docker-compose.yml` | Erro de sintaxe |
| Testes | Roda o `pytest` e publica o resumo na página da execução | Qualquer teste falhando |
| Dependências | `pip-audit` sobre o `requirements.txt` | Qualquer vulnerabilidade conhecida |
| Imagem | Constrói a imagem Docker | Falha no build |
| Trivy | Analisa a imagem | Vulnerabilidade crítica que já tenha correção |
| Fumaça | Sobe o container e chama o `/health` | Resposta diferente de `"status": "ok"` ou versão errada |
| Publicação | Envia a imagem ao GHCR | Só roda em push na `main` ou em tag, se tudo acima passar |

Tags publicadas em `ghcr.io/luiseduardotrsa/nexplay`:

- `sha-<7 dígitos do commit>` em todo push na `main` e em toda tag.
- `<versão>` e `latest` quando a tag do Git é `v<versão>` (por exemplo, `v1.0.0` publica `1.0.0`).

## Implantação, atualização e rollback

A implantação usa a imagem publicada no GHCR, escolhida por `IMAGE_TAG`, sem build local:

```bash
IMAGE_TAG=1.1.0 docker compose up -d --no-build --wait
curl http://localhost:8000/health
```

O rollback é o mesmo comando com a tag anterior. O passo a passo testado, com os resultados e o impacto de mudanças no banco, está em `docs/IMPLANTACAO.md`.

## Variáveis de ambiente

Todas são opcionais; o modelo está em `.env.example`.

| Variável | Padrão | Descrição |
|---|---|---|
| `DATABASE_PATH` | `database/sistema.db` | Caminho do arquivo SQLite |
| `LOG_LEVEL` | `INFO` | Nível mínimo dos logs |
| `APP_VERSION` | `dev` | Versão informada no `/health` e nos logs |
| `IMAGE_NAME` | `ghcr.io/luiseduardotrsa/nexplay` | Imagem usada pelo Compose |
| `IMAGE_TAG` | `latest` | Versão da imagem usada pelo Compose |
| `PORT` | `8000` | Porta publicada pelo Compose |

## Saúde e logs

- `GET /health` devolve `200` com `"status": "ok"` quando o banco responde, e `503` quando não responde.
- Os logs saem no terminal, uma linha JSON por evento: inicialização, cada requisição (método, caminho, status e duração) e erros.
- Exemplos de requisição prontos em `requisicoes.http`.
- Roteiro de simulação de falha em `docs/SIMULACAO_FALHA.md`.

## Endpoints

| Método | Caminho | Descrição |
|---|---|---|
| GET | `/health` | Estado da aplicação e do banco |
| GET | `/api/jogos?genero=` | Lista o catálogo, com filtro opcional por gênero |
| GET | `/api/generos` | Lista os gêneros do catálogo |
| GET | `/api/usuarios` | Lista os usuários |
| GET | `/api/usuarios/{id}/avaliacoes` | Histórico de avaliações do usuário |
| POST | `/api/usuarios/{id}/avaliacoes` | Avalia um jogo (`{"jogo_id": 14, "nota": 4.5}`) |
| DELETE | `/api/usuarios/{id}/avaliacoes/{jogo_id}` | Remove uma avaliação |
| GET | `/api/usuarios/{id}/recomendacoes?limite=&genero=` | Recomendações (até 10 requisições por hora por usuário) |
