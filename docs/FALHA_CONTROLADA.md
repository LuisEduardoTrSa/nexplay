# Falha controlada no pipeline e correção

Registro de uma falha real do pipeline, provocada de propósito, e da correção feita no mesmo pull request.

- Pull request: https://github.com/LuisEduardoTrSa/nexplay/pull/9
- Branch: `fix/falha-controlada`

## 1. O erro introduzido

Commit `2dad990`, em `backend/recommendation_engine.py`:

```diff
-BONUS_DIFICULDADE = 1.25
+BONUS_DIFICULDADE = 1.05
```

`BONUS_DIFICULDADE` é o multiplicador aplicado aos jogos difíceis quando o usuário tem média 4,0 ou mais nesse perfil. É uma regra de negócio coberta pelos testes do ranking.

## 2. A falha no pipeline

- Execução com falha: https://github.com/LuisEduardoTrSa/nexplay/actions/runs/49666232675
- Job que falhou: https://github.com/LuisEduardoTrSa/nexplay/actions/runs/49666232675/job/152977926733

| Etapa | Resultado |
|---|---|
| Checkout, Python, instalação | Sucesso |
| Validar o código e o Compose | Sucesso |
| **Rodar os testes** | **Falha** (`Process completed with exit code 1`) |
| Publicar o resumo e guardar o relatório dos testes | Sucesso (rodam mesmo com falha) |
| Verificar dependências vulneráveis | Não executada |
| Job "Imagem Docker, fumaça e publicação" | Não executado |

Como o job da imagem depende do job dos testes, nenhuma imagem foi construída nem publicada.

## 3. Como a causa foi identificada

1. Na página do pull request, o check "Validação, testes e dependências" aparece em vermelho.
2. Abrindo a execução, a etapa em vermelho é "Rodar os testes". As anteriores passaram, então o problema não é de instalação nem de sintaxe.
3. O log da etapa lista os testes que falharam e a diferença entre o valor obtido e o esperado.

Os mesmos testes, rodados localmente no commit `2dad990`, mostram:

```
FAILED tests/test_recommendation_engine.py::test_ranking_igual_ao_registrado[1-Todos]
FAILED tests/test_recommendation_engine.py::test_ranking_igual_ao_registrado[1-Ação]
FAILED tests/test_recommendation_engine.py::test_ranking_igual_ao_registrado[1-RPG]
3 failed, 45 passed

Index | Obtained            | Expected
0     | 0.5194736842105263  | 0.6184210526315789
1     | 0.5194736842105263  | 0.6184210526315789
```

Leitura do resultado:

- Só o usuário 1 falha. Ele é o único com perfil de jogos difíceis; os usuários 2 e 3 continuam passando.
- A ordem dos jogos está certa, mas os escores estão menores.
- A razão entre obtido e esperado é `0.5194 / 0.6184 = 0.84`, a mesma de `1.05 / 1.25`.

Conclusão: o multiplicador do perfil de dificuldade foi alterado.

O log completo da etapa "Rodar os testes" está na página do job que falhou: https://github.com/LuisEduardoTrSa/nexplay/actions/runs/49666232675/job/152977926733

## 4. A correção

Novo commit no mesmo pull request, restaurando o valor:

```diff
-BONUS_DIFICULDADE = 1.05
+BONUS_DIFICULDADE = 1.25
```

- Commit da correção: `db8e99f`
- Execução com sucesso: https://github.com/LuisEduardoTrSa/nexplay/actions/runs/49666699335

Localmente, depois da correção: `48 passed`.

## 5. Regras seguidas

- O pull request não foi mesclado enquanto o pipeline estava falhando.
- A execução com falha não foi apagada nem reexecutada; ela continua no histórico do Actions.
- A correção foi um novo commit, sem reescrever o histórico da branch.
