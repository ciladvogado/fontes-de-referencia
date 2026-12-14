# fontes-de-referencia

Tabelas oficiais para reutilizar em páginas e sistemas. Todas vêm da API pública do IBGE, sem login.

## Atualização

- Automática no dia 1 de cada mês (GitHub Actions, `.github/workflows/atualizar.yml`).
- Manual: aba **Actions** → **Atualizar tabelas** → **Run workflow**.
- Os arquivos só mudam quando os dados mudam. Nesse caso há um commit, uma linha no [CHANGELOG.md](CHANGELOG.md) e uma tag com a data (`AAAA-MM-DD`).
- O script aborta sem gravar nada se houver código repetido, código fora de 7 dígitos, UF inválida ou queda de mais de 1% na quantidade de registros.
- O GitHub desativa agendamentos de repositórios públicos após 60 dias sem atividade. Se receber o aviso, reative na aba **Actions**.

Para rodar no seu computador (Python 3, sem instalar nada): `python scripts/atualizar.py`

## CNAE: subclasses

Fonte: <https://servicodados.ibge.gov.br/api/v2/cnae/subclasses>

Arquivos: `cnae/subclasses.json` e `cnae/subclasses.csv`, um registro por subclasse.

| Campo (JSON) | Colunas no CSV | Descrição |
|---|---|---|
| `codigo` | `codigo` | Subclasse, 7 dígitos |
| `codigo_formatado` | `codigo_formatado` | Formato `0000-0/00` |
| `descricao` | `descricao` | Descrição da subclasse |
| `classe` | `classe_codigo`, `classe_descricao` | Classe |
| `grupo` | `grupo_codigo`, `grupo_descricao` | Grupo |
| `divisao` | `divisao_codigo`, `divisao_descricao` | Divisão |
| `secao` | `secao_codigo`, `secao_descricao` | Seção (letra) |

No JSON, cada nível é um objeto `{"codigo": ..., "descricao": ...}`.

## Municípios

Fonte: <https://servicodados.ibge.gov.br/api/v1/localidades/municipios>

Arquivos: `municipios/municipios.json` e `municipios/municipios.csv`, um registro por município.

| Campo | Descrição |
|---|---|
| `codigo_ibge` | Código do IBGE, 7 dígitos |
| `nome` | Nome do município |
| `uf` | Sigla da UF |
| `uf_nome` | Nome da UF |
| `regiao` | Grande região |

`municipios/por-uf.json` é um objeto `{"AC": ["Acrelândia", ...], ...}`, com os nomes em ordem alfabética, para listas de seleção.

## Formato dos arquivos

- UTF-8. CSV separado por ponto e vírgula.
- Códigos são texto, para não perder o zero à esquerda. No Excel, importe por **Dados → De Text/CSV**, escolha UTF-8 e marque as colunas de código como texto.
- Cada pasta tem um `metadata.json` (fonte, `baixado_em`, `quantidade` e `sha256` dos arquivos) e uma pasta `original/` com a resposta bruta da API. `baixado_em` é a data do download que gerou a versão atual.

## Uso pelo jsDelivr

Base: `https://cdn.jsdelivr.net/gh/ciladvogado/fontes-de-referencia@main/`

- <https://cdn.jsdelivr.net/gh/ciladvogado/fontes-de-referencia@main/cnae/subclasses.json>
- <https://cdn.jsdelivr.net/gh/ciladvogado/fontes-de-referencia@main/cnae/subclasses.csv>
- <https://cdn.jsdelivr.net/gh/ciladvogado/fontes-de-referencia@main/cnae/metadata.json>
- <https://cdn.jsdelivr.net/gh/ciladvogado/fontes-de-referencia@main/municipios/municipios.json>
- <https://cdn.jsdelivr.net/gh/ciladvogado/fontes-de-referencia@main/municipios/municipios.csv>
- <https://cdn.jsdelivr.net/gh/ciladvogado/fontes-de-referencia@main/municipios/por-uf.json>
- <https://cdn.jsdelivr.net/gh/ciladvogado/fontes-de-referencia@main/municipios/metadata.json>

`@main` acompanha a versão mais recente (o cache do jsDelivr pode demorar algumas horas). Em sistemas em produção, fixe uma versão trocando `@main` pela tag, por exemplo `@2026-12-14`.
