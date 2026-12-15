# Roteiro: simular uma falha após a implantação

Objetivo: mostrar que uma falha no banco de dados é percebida pelo `GET /health` e explicada pelos logs.

A falha simulada é a perda do conteúdo do banco, como aconteceria se o volume de dados fosse montado vazio ou o arquivo fosse corrompido.

Os comandos são para PowerShell, a partir da raiz do projeto.

## 1. Subir a aplicação com um banco separado

```powershell
$env:DATABASE_PATH = "$PWD\dados\nexplay.db"
$env:APP_VERSION = "1.0.0"
New-Item -ItemType Directory -Force dados
.venv\Scripts\python -m uvicorn api:app --app-dir backend --port 8000 --no-access-log
```

Os logs aparecem neste terminal, uma linha JSON por evento. Os próximos passos são feitos em outro terminal.

## 2. Confirmar que está saudável

```powershell
curl.exe -i http://localhost:8000/health
```

Resposta esperada: `HTTP/1.1 200 OK`

```json
{"status":"ok","banco":"ok","jogos":32,"versao":"1.0.0"}
```

## 3. Provocar a falha

```powershell
Copy-Item dados\nexplay.db dados\backup.db
Clear-Content dados\nexplay.db
```

O arquivo do banco continua existindo, mas sem nenhuma tabela.

## 4. Detectar pelo `/health`

```powershell
curl.exe -i http://localhost:8000/health
```

Resposta esperada: `HTTP/1.1 503 Service Unavailable`

```json
{"status":"erro","banco":"indisponivel","versao":"1.0.0"}
```

## 5. Identificar a causa pelos logs

No terminal da aplicação aparecem duas linhas de nível `ERROR`:

```json
{"horario": "...", "nivel": "ERROR", "origem": "nexplay", "mensagem": "Verificação de saúde falhou", "evento": "health_falhou", "causa": "no such table: jogos"}
{"horario": "...", "nivel": "ERROR", "origem": "nexplay", "mensagem": "Requisição atendida", "evento": "requisicao", "metodo": "GET", "caminho": "/health", "status": 503, "duracao_ms": 2.2}
```

O campo `causa` mostra o problema: a tabela `jogos` não existe mais.

Chamar um endpoint de negócio no mesmo estado devolve `500` com `{"detail":"Erro interno."}`, e o log registra `"mensagem": "Erro não tratado"` com o rastro completo no campo `erro`. O cliente não recebe detalhes internos; eles ficam só no log.

## 6. Corrigir e confirmar

```powershell
Copy-Item dados\backup.db dados\nexplay.db -Force
curl.exe -i http://localhost:8000/health
```

Resposta esperada: `HTTP/1.1 200 OK`, com `"status":"ok"`.

## O que observar

| Momento | `/health` | Log |
|---|---|---|
| Antes da falha | 200, `status: ok` | `INFO`, status 200 |
| Durante a falha | 503, `banco: indisponivel` | `ERROR`, `health_falhou`, com a causa |
| Depois da correção | 200, `status: ok` | `INFO`, status 200 |
