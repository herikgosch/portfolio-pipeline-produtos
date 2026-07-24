# Pipeline de catálogo mestre de produtos

Projeto de portfólio que demonstra como integrar fontes independentes, aplicar contratos de dados e publicar um catálogo mestre explicável. A solução usa somente dados sintéticos e foi desenhada para evidenciar competências de engenharia de dados sem depender de serviços externos.

## Problema genérico

Catálogos mantidos por áreas diferentes podem representar o mesmo produto com identificadores, níveis de completude e datas de atualização distintos. Unir essas informações sem rastreabilidade cria riscos: registros diferentes podem ser combinados por engano, divergências podem desaparecer e valores inválidos podem chegar à publicação.

Este pipeline transforma três fontes fictícias em um catálogo canônico. Cada valor publicado preserva seus candidatos, sua fonte e a regra utilizada para selecioná-lo.

## Competências demonstradas

- contratos de dados e detecção de schema drift;
- normalização determinística;
- correspondência exata, normalizada e por alias explícito;
- deduplicação e bloqueio de ambiguidades;
- golden record e precedência por atributo;
- resolução auditável de conflitos;
- linhagem por campo;
- qualidade e quarentena;
- publicação atômica de múltiplos arquivos;
- Excel como interface e JSONL como formato de integração;
- testes automatizados e CI em Python 3.11 e 3.12.

## Arquitetura

```text
Configurações TOML
        │
        ▼
Contratos e leitores ──► schema drift / erros estruturais
        │
        ▼
Normalização ──► registros inválidos para quarentena
        │
        ▼
Correspondência ──► exata / normalizada / alias / fonte única
        │
        ▼
Golden record ──► precedência / tolerância / conflitos
        │
        ▼
Linhagem + qualidade + indicadores
        │
        ▼
Publicação temporária, releitura e substituição atômica
        │
        ├── Excel
        ├── JSON
        └── JSONL
```

Os módulos em `src/portfolio_pipeline_produtos` separam configuração, leitura, normalização, validação, matching, precedência, linhagem, qualidade, métricas, relatórios e publicação.

## Fontes sintéticas

`examples/demo_sources.json` contém três conjuntos escritos exclusivamente para a demonstração:

- **Source A — Core Catalog:** identidade e atributos centrais;
- **Source B — Commercial Attributes:** atributos comerciais;
- **Source C — Logistics Attributes:** medidas e embalagem.

O exemplo inclui registros válidos, correspondência normalizada, aliases, fontes únicas, conflitos, tolerância numérica, duplicidades, medidas inválidas, chave vazia, quarentena e uma coluna extra para schema drift.

Campos opcionais repetidos entre fontes permitem demonstrar reconciliação. Eles são fictícios e não representam um modelo operacional externo.

## Contratos e schema drift

`config/mappings.example.toml` declara, por fonte:

- arquivo e aba;
- chave primária;
- cabeçalhos obrigatórios e opcionais;
- tipo e normalização de cada coluna;
- enums;
- política para colunas extras.

Política desta versão:

- arquivo, aba ou coluna obrigatória ausente: erro estrutural;
- cabeçalho duplicado: erro estrutural;
- coluna extra: alerta de schema drift;
- tipo incompatível no registro: quarentena;
- nenhuma mudança de esquema é aceita silenciosamente.

## Esquema canônico

O catálogo mestre contém:

```text
master_product_id, product_name, category, brand, barcode, unit,
sales_description, sales_enabled, launch_date, weight_kg, width_cm,
height_cm, depth_cm, package_unit, source_count, completeness_score,
record_status, matching_method, has_conflict, conflict_fields,
last_updated_at
```

Identificador mestre, contagem de fontes, completude, status, método de correspondência, conflitos e data final são calculados pelo pipeline.

## Correspondência

A ordem é fixa:

1. chave exata;
2. identificador normalizado;
3. alias explícito;
4. registro isolado permitido;
5. quarentena.

Identificadores são tratados como texto, espaços e separadores permitidos são normalizados e zeros à esquerda são preservados. Não existe fuzzy matching, busca aproximada, modelo probabilístico ou aprendizado de máquina.

Aliases ficam em `config/aliases.example.toml`. Duplicidades, ciclos, fontes desconhecidas e destinos ambíguos invalidam a configuração.

## Identificador mestre

- quando existe registro válido da fonte central, seu identificador normalizado é usado;
- quando há alias, o destino canônico é usado;
- um produto válido presente somente em outra fonte recebe `MASTER_<SOURCE>_<ID>`;
- ambiguidades não recebem golden record publicável;
- nenhuma UUID aleatória é utilizada.

## Golden record e precedência

`config/precedence.example.toml` define uma regra por atributo. Estratégias aceitas:

- `preferred_then_fallback`;
- `latest_non_empty`;
- `first_non_empty`;
- `require_consensus`.

Configurações não executam código e não aceitam expressões livres. Empates por data usam prioridade da fonte e identificador normalizado.

Nenhuma divergência é eliminada silenciosamente. Mesmo um conflito resolvido permanece na linhagem e na saída de conflitos.

## Tolerância numérica

Campos quantitativos podem declarar tolerância não negativa. A comparação utiliza `Decimal`.

- candidatos dentro da tolerância: `resolved_within_tolerance`;
- candidatos fora da tolerância: conflito conforme a criticidade;
- tolerância nunca é aplicada a identificadores, textos ou enums.

## Convenção numérica

São aceitos:

- `1234`;
- `1234.56`;
- `1234,56`;
- valores numéricos reais finitos.

São rejeitados:

- `1.234,56`;
- `1,234.56`;
- separadores de milhar;
- booleanos usados como números;
- NaN e infinito;
- medidas negativas;
- formatos ambíguos.

Não há interpretação silenciosa de convenções incompatíveis.

## Linhagem

Cada atributo gera uma entrada contendo:

- valor e fonte selecionados;
- valores, fontes e datas candidatos;
- estratégia e regra aplicada;
- tolerância;
- conflito;
- status e motivo da resolução.

A linhagem fica em aba própria e acompanha cada registro do JSONL.

## Completude

A fórmula é pública:

```text
campos obrigatórios preenchidos / total de campos obrigatórios × 100
```

Todos os campos obrigatórios têm peso igual. O cálculo usa `Decimal`, é limitado ao intervalo de 0 a 100 e arredondado para duas casas com `ROUND_HALF_UP`. Campos opcionais não reduzem a pontuação. Completude não é modelo estatístico.

## Qualidade, conflitos e quarentena

Status possíveis:

- `published`;
- `published_with_warning`;
- `quarantined`;
- `rejected`.

Somente os dois primeiros entram no catálogo final. Fonte única, fallback ou conflito resolvido geram alerta. Conflito crítico sem consenso coloca o golden record em quarentena.

Quarentena isolada não significa falha global. A execução continua quando as taxas mínimas por fonte e de publicação global são atendidas. Os limites do exemplo são demonstrativos.

## Indicadores

O resumo inclui volumes e aceitação por fonte, quarentena, schema drift, produtos por quantidade de fontes, métodos de correspondência, conflitos, completude, contribuição de atributos e taxa global de publicação.

## Publicação atômica

As saídas são geradas em um diretório temporário dentro de `runtime/`, relidas e reconciliadas antes da substituição. Em caso de falha, as saídas anteriores são restauradas e os temporários são removidos.

Não há histórico permanente, backup acumulativo, fingerprint persistente ou estado de idempotência. Sem `--overwrite`, arquivos existentes são preservados.

## Arquivos de saída

`runtime/` recebe:

- `master_product_catalog.xlsx`;
- `master_product_catalog.jsonl`;
- `pipeline_summary.json`;
- `quarantine.jsonl`, quando necessário.

O Excel possui seis abas: Executive Summary, Master Catalog, Field Lineage, Conflict Resolution, Quarantine e Source Quality. JSONL demonstra integração registro a registro; Excel é uma interface de análise.

Nenhuma saída gerada deve ser versionada.

## Instalação

Requer Python 3.11 ou superior.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m pip check
```

Em Linux ou macOS, use o script de ativação correspondente em `.venv/bin/`.

## Gerar as fontes

```powershell
python examples/generate_demo_workbooks.py
```

Para substituir somente as três fontes sintéticas esperadas:

```powershell
python examples/generate_demo_workbooks.py --overwrite
```

## Validar sem publicar

```powershell
pipeline-produtos --config config/config.example.toml --validate-only
```

## Executar

```powershell
pipeline-produtos --config config/config.example.toml
```

Se as saídas esperadas já existirem:

```powershell
pipeline-produtos --config config/config.example.toml --overwrite
```

Códigos de saída:

- `0`: pipeline válido;
- `2`: configuração inválida;
- `3`: contrato ou qualidade mínima não atendida;
- `4`: saída existente;
- `5`: erro inesperado.

Mensagens de terminal não exibem caminhos absolutos nem registros problemáticos completos.

## Exemplo resumido

A demonstração produz publicação parcial válida:

- um produto com chave exata nas três fontes;
- um produto reconciliado após normalização;
- produtos vinculados por aliases explícitos;
- divergências resolvidas por precedência;
- uma medida resolvida dentro da tolerância;
- um conflito crítico retido;
- registros inválidos em quarentena;
- um alerta de schema drift.

## Testes e CI

```powershell
python -m pytest
```

Os testes usam somente `tmp_path` e dados sintéticos. Cobrem configurações, contratos, normalização, matching, precedência, linhagem, qualidade, publicação, Excel, JSON, JSONL, CLI e segurança.

O GitHub Actions executa `pip check` e `pytest` em Python 3.11 e 3.12 para push e pull request. O workflow não usa segredos, não publica pacotes e não envia workbooks.

## Limitações

- o matching é propositalmente determinístico e não encontra nomes semelhantes;
- aliases precisam ser mantidos explicitamente;
- a primeira versão processa workbooks locais;
- a transação protege o conjunto de saídas no mesmo sistema de arquivos;
- os limites e dados existem apenas para demonstração;
- o pipeline não substitui governança ou revisão humana.

## Segurança e dados

Todos os dados são sintéticos. O projeto não contém dados corporativos, credenciais ou caminhos locais. O `.gitignore` reduz o risco de versionar runtime e artefatos, mas não substitui revisão humana antes de qualquer publicação.

