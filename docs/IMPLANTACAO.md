# Entrega, implantação, atualização e rollback

## Construção, teste, entrega e implantação neste projeto

| Etapa | O que é | Onde acontece | Resultado |
|---|---|---|---|
| Construção | Transformar o código em uma imagem Docker executável | Job "Imagem Docker" do pipeline (`docker build`) | Imagem `nexplay:ci` dentro do executor do GitHub |
| Teste | Verificar que o código e a imagem funcionam | `pytest`, `pip-audit`, Trivy e teste de fumaça no `/health` | Pipeline verde ou vermelho |
| Entrega | Publicar a imagem aprovada em um lugar de onde possa ser baixada | Etapa "Publicar no GHCR", só em push na `main` ou em tag `v*` | `ghcr.io/luiseduardotrsa/nexplay:<tag>` |
| Implantação | Colocar uma versão publicada para rodar | Máquina de destino, com `docker compose` | Container no ar, respondendo ao `/health` |

O pipeline vai até a entrega, de forma automática. A implantação é manual: alguém escolhe a versão e executa o Compose. Isso é entrega contínua, não implantação contínua.

A implantação nunca reconstrói a imagem. Ela baixa do GHCR exatamente a imagem que passou pelos testes.

## Versões publicadas

| Versão | Tag do Git | Commit | Imagem | Digest |
|---|---|---|---|---|
| 1.0.0 | `v1.0.0` | `7d1739d` | `ghcr.io/luiseduardotrsa/nexplay:1.0.0` | `sha256:8e70e1753d7b867a233fe9bd26019c14cd6919896a96faf43bd7e875030593d2` |
| 1.1.0 | `v1.1.0` | `c8121eb` | `ghcr.io/luiseduardotrsa/nexplay:1.1.0` | `sha256:94f5baeb1164bbc19a275f54c32c412b3273a8558e35962be216b72c85fb21e5` |

A versão 1.1.0 acrescenta o endpoint `GET /api/generos`. É por ele que se percebe qual versão está no ar, além do campo `versao` do `/health`.

- Execução do pipeline da `v1.0.0`: https://github.com/LuisEduardoTrSa/nexplay/actions/runs/49668190352
- Execução do pipeline da `v1.1.0`: https://github.com/LuisEduardoTrSa/nexplay/actions/runs/49668843999

## Pré-requisitos

- Docker com Compose.
- O arquivo `docker-compose.yml` deste repositório.
- A imagem é pública; não é preciso fazer login no GHCR.

Os comandos abaixo são para PowerShell, na raiz do projeto.

## 1. Implantar a versão 1.0.0

```powershell
$env:IMAGE_TAG = "1.0.0"
docker compose pull
docker compose up -d --no-build --wait
docker compose ps
curl.exe http://localhost:8000/health
curl.exe -i http://localhost:8000/api/generos
```

- `--no-build` garante que o Compose use a imagem do GHCR e não construa uma local.
- `--wait` só devolve o terminal quando o healthcheck do container estiver `healthy`.

Resultado obtido:

```
ghcr.io/luiseduardotrsa/nexplay:1.0.0 | Up 6 seconds (healthy)
{"status":"ok","banco":"ok","jogos":32,"versao":"1.0.0"}
/api/generos -> HTTP 404
```

## 2. Atualizar para a versão 1.1.0

```powershell
$env:IMAGE_TAG = "1.1.0"
docker compose pull
docker compose up -d --no-build --wait
curl.exe http://localhost:8000/health
curl.exe http://localhost:8000/api/generos
```

O Compose percebe que a imagem mudou, remove o container antigo e cria um novo com o mesmo volume de dados.

Resultado obtido:

```
ghcr.io/luiseduardotrsa/nexplay:1.1.0 | Up 6 seconds (healthy)
{"status":"ok","banco":"ok","jogos":32,"versao":"1.1.0"}
/api/generos -> HTTP 200 ["Ação","Hero Shooter","Narrativo","RPG"]
```

## 3. Rollback para a versão 1.0.0

```powershell
$env:IMAGE_TAG = "1.0.0"
docker compose up -d --no-build --wait
curl.exe http://localhost:8000/health
curl.exe -i http://localhost:8000/api/generos
```

O rollback é a mesma operação da atualização, apontando para a tag anterior. Como a imagem 1.0.0 já está na máquina, a troca leva poucos segundos.

Resultado obtido:

```
ghcr.io/luiseduardotrsa/nexplay:1.0.0 | Up 6 seconds (healthy)
{"status":"ok","banco":"ok","jogos":32,"versao":"1.0.0"}
/api/generos -> HTTP 404
```

## Dados durante a atualização e o rollback

No teste, uma avaliação foi gravada na versão 1.0.0 antes da atualização:

| Momento | Avaliações do usuário 1 |
|---|---|
| 1.0.0, recém-implantada | 2 |
| 1.0.0, depois de avaliar um jogo | 3 |
| Depois de atualizar para 1.1.0 | 3 |
| Depois do rollback para 1.0.0 | 3 |

O banco fica no volume `dados`, fora do container, e por isso sobrevive às trocas de versão.

## Impacto de mudanças no banco durante o rollback

O rollback troca o código, não o banco. O volume continua como a versão mais nova o deixou.

Entre a 1.0.0 e a 1.1.0 o rollback foi seguro porque a estrutura do banco é a mesma nas duas: a 1.1.0 só lê uma coluna que já existia.

Quando uma versão muda a estrutura do banco, o cuidado é outro:

| Mudança feita pela versão nova | Efeito no rollback |
|---|---|
| Nova tabela ou nova coluna opcional | Seguro. A versão antiga ignora o que não conhece. |
| Coluna obrigatória sem valor padrão | A versão antiga falha ao gravar, porque não preenche a coluna. |
| Coluna ou tabela removida ou renomeada | A versão antiga falha ao ler. Os dados removidos não voltam com o rollback. |
| Dados convertidos para outro formato | A versão antiga pode interpretar os dados de forma errada. |

Neste projeto há uma particularidade: o `schema.sql` só é aplicado quando o banco ainda não existe. Uma versão que altere o `schema.sql` não muda um banco que já está no volume. Uma mudança de estrutura precisaria de um script de migração executado na implantação.

Práticas para manter o rollback possível:

1. Fazer backup do volume antes de atualizar:
   ```powershell
   docker compose cp api:/dados/nexplay.db backup-nexplay.db
   ```
2. Preferir mudanças aditivas: acrescentar tabelas e colunas opcionais em uma versão e só remover o que é antigo em uma versão posterior, quando não houver mais chance de voltar.
3. Depois de qualquer troca de versão, conferir o `/health` e os logs (`docker compose logs api`).

## Encerrar o ambiente

```powershell
docker compose down
```

Para apagar também os dados: `docker compose down -v`.
