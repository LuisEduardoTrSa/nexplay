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
| GET | `/api/usuarios` | Lista os usuários |
| GET | `/api/usuarios/{id}/avaliacoes` | Histórico de avaliações do usuário |
| POST | `/api/usuarios/{id}/avaliacoes` | Avalia um jogo (`{"jogo_id": 14, "nota": 4.5}`) |
| DELETE | `/api/usuarios/{id}/avaliacoes/{jogo_id}` | Remove uma avaliação |
| GET | `/api/usuarios/{id}/recomendacoes?limite=&genero=` | Recomendações (até 10 requisições por hora por usuário) |
