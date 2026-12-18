# monitoramento-ppag
Scripts e rotinas para tratamento, análise e geração de tabelas, gráficos e demonstrativos do monitoramento do PPAG de Minas Gerais.

## Organização do código

- `main.py` coordena a preparação das bases compartilhadas e chama os geradores dos demonstrativos selecionados.
- `src/preparar.py` reúne leitura, padronização e checagem de período.
- `src/preparar_acoes.py` compartilha a leitura, as chaves e a LOA entre Execução Global e Desempenho.
- `src/preparar_mapas.py` lê a malha municipal de MG, reúne os municípios nas
  13 regiões intermediárias e associa indicadores pelo código territorial.
- `src/imrs/preparar_imrs.py` carrega as bases da seção e aplica o filtro de exclusão lógica ao
  planejamento do IMRS, o recorte dos 50 municípios, os pesos populacionais e o rateio.
- `src/imrs/` tem um arquivo por tabela e por mapa. `gerar.py` calcula e
  confere as tabelas e coordena a entrega completa do IMRS.
- `src/exportacao/` reúne a formatação e a gravação de Excel, Word, gráficos e Parquets.
- `src/execucao_global/`, `src/desempenho/` e `src/regionalizacao/` têm um script
  por componente e uma rotina de execução por seção.
- `src/pessoal/` gera a Tabela 12 de Pessoal e Auxílios.

Os cálculos das tabelas e dos dados dos gráficos podem ser verificados em memória.
Os comandos de geração produzem o conjunto completo de cada demonstrativo.

## RIM completo em um comando

No terminal do VS Code, a partir da raiz do projeto, instale as dependências uma vez com `poetry install`. Depois, gere o bimestre desejado:

```powershell
poetry run python main.py --ano 2026 --bimestre 4 --rim
```

Para esse exemplo, a pasta `outputs/2026/` recebe o Word consolidado
`4bim_2026_00_rim_geral.docx`, o texto em Markdown e as planilhas
com as Tabelas 1 a 12, os dois gráficos e os sete mapas. O Word consolidado
reúne a introdução e as seções 2.1 a 2.5, com tabelas editáveis e os gráficos
e mapas inseridos nos pontos indicados pela redação.

O layout Opção 10 é aplicado em `src/exportacao/layout_word.py`. No Windows com
Microsoft Word instalado, o comando atualiza a paginação do sumário durante a
geração. Em outros ambientes, abra o documento no Word e atualize o campo com F9.

Os manifestos e as memórias dos cinco demonstrativos ficam juntos em
`outputs/2026/execucoes/2026_4bim/<id>/`.
O comando confere a presença das bases locais antes de abrir a rodada.
O cadastro de ações e o TXT de localizadores ficam na pasta do bimestre em
`data/raw/monitoramento/`. Pessoal e Auxílios usa o QDD Fiscal e o CSV do BO
do mesmo exercício. Os comandos avulsos continuam disponíveis.

## Produtos do IMRS

Na primeira vez, baixe a [malha municipal de MG de 2025](https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/malhas_municipais/municipio_2025/UFs/MG/)
do IBGE e guarde o ZIP em `data/auxiliares/MG_Municipios_2025.zip`.
O comando gera o conjunto completo do IMRS, com as Tabelas 9 a 11 e os Mapas 6 e 7.

```powershell
poetry install
poetry run python main.py --ano 2026 --bimestre 2
```

O comando lê as quatro bases em `data/raw` e grava `outputs/2026/2bim_2026_11_tab_09_11_imrs.xlsx`,
com uma aba por tabela e a memória de cálculo municipal. As bases incluídas
cobrem os três primeiros bimestres de 2026. Os padrões são IMRS de 2024 e
estimativa populacional IBGE de 2025, correspondente à aba manual `pop_2025_ibge`.
Use `--ano-imrs` e `--ano-populacao` para escolher outras
edições disponíveis e `--saida` para definir o caminho do arquivo.

O Excel aplica o padrão azul do RIM e inclui subtotais e totais. O texto, as
tabelas editáveis e os mapas do IMRS integram a seção 2.4 do Word gerado com
`--rim`. A média estadual no texto é a soma dos valores elegíveis em Minas
Gerais dividida pelos 853 municípios.

A mesma execução registra os DataFrames em Parquet em
`data/processed/imrs/<ano>/<bimestre>bim/imrs_<edição>_pop_<ano>/<execução>/`.
O caminho é exibido ao final. Cada pasta guarda as quatro bases preparadas,
o recorte do IMRS, a referência populacional, os pesos dos municípios do
recorte, as duas bases com `valor_imrs`, as três tabelas e a memória municipal.
Essas cópias servem para conferência. O comando lê `data/raw` a cada rodada.

## Mapas 6 e 7 do IMRS

Os mapas usam os resultados da Tabela 11 em memória, cruzados com a malha
pelo código IBGE. O Mapa 6 usa o programado anual e o Mapa 7 usa o realizado
acumulado. Os dois PNGs saem junto dos outros arquivos, em `outputs/<ano>/` por padrão.

Para refazer os mapas a partir de um Excel já pronto:

```powershell
poetry run python -m src.imrs.mapas --ano 2026 --bimestre 2
```

Nesse comando, `--malha` aceita outra malha local com o campo `CD_MUN`,
`--tabela` indica outro Excel com a aba `Tabela 11` e `--saida` define a pasta
dos PNGs.

A preparação cartográfica aceita a relação entre código IBGE e região
intermediária para formar os limites dos Mapas 1 a 5 a partir da mesma
malha municipal. O desenho e os cálculos desses mapas estão em
`src/regionalizacao/`.

## Desempenho Consolidado

Gerar Tabelas 5 e 6 e Gráficos 1 e 2 a partir dos TXT de ações e localizadores
do bimestre em `data/raw/monitoramento/`.

```powershell
poetry run python -m src.desempenho.gerar --ano 2026 --bimestre 3
```

Cada componente possui um script comentado em `src/desempenho/`. A execução
grava um Excel com as duas tabelas e dois PNGs em
`outputs/<ano>/`. O argumento `--saida` escolhe outra
pasta. As ações classificadas, tabelas e dados dos gráficos ficam registrados
em `data/processed/desempenho/<ano>/<bimestre>bim/<execução>/`.

O desempenho físico usa a programação inicial acumulada até o bimestre.
A validade orçamentária usa a previsão da LOA diferente de zero. A validade
física acrescenta as ações não orçamentárias. Os filtros são aplicados nas
contagens. Os gráficos recalculam percentuais excluindo Sem meta estabelecida.

## Execução Global

```powershell
poetry run python -m src.execucao_global.gerar --ano 2026 --bimestre 3
```

Os scripts comentados de cada Tabela 1 a 4 ficam em `src/execucao_global/`.
O Excel sai em `outputs/<ano>/`. A rotina confere os
totais anual, programado até o bimestre e realizado das quatro tabelas com
a base de ações. O argumento `--saida` escolhe outra pasta.

## Regionalização

```powershell
poetry run python -m src.regionalizacao.gerar --ano 2026 --bimestre 3
```

Gera as Tabelas 7 e 8 em Excel e um PNG por Mapa 1 a 5. Cada componente
possui um script comentado em `src/regionalizacao/`. As saídas ficam em
`outputs/<ano>/`. Os argumentos `--saida`,
`--ano-populacao` e `--malha` identificam a pasta, a edição da população
e a malha municipal. Regionalização e IMRS usam a mesma estimativa IBGE 2025,
com total de 21.393.441 habitantes. Os pesos são calculados diretamente
das populações municipais dessa base.

O programado desconsidera os registros marcados com exclusão lógica de ação.
O per capita estadual divide o executado total pela população de MG.
As conferências com as ações sinalizam divergências de origem, como a
diferença de R$ 10.714,63 do realizado de fevereiro de 2026.

As duas rotinas registram os DataFrames em `data/processed/global/` e
`data/processed/regionalizacao/`, identificados por ano, bimestre e execução.

Para gerar o IMRS e a Regionalização no mesmo comando:

```powershell
poetry run python main.py --ano 2026 --bimestre 3 --regionalizacao
```

A execução conjunta lê uma vez o planejamento, o monitoramento de localizadores,
a população e a malha municipal. IMRS e Regionalização usam a mesma malha
validada e projetada. Os nomes das regiões vêm da leitura do planejamento,
antes do filtro de exclusão lógica. O Excel e os cinco mapas da Regionalização
saem na mesma pasta do Excel do IMRS.

Para rodar os quatro demonstrativos implementados em conjunto:

```powershell
poetry run python main.py --ano 2026 --bimestre 3 --regionalizacao --global-desempenho
```

Cada demonstrativo gera todos os seus componentes. A Execução Global gera as
Tabelas 1 a 4 e o Desempenho gera as Tabelas 5 e 6 e os Gráficos 1 e 2. Ambos
usam uma leitura de `acoes_monitoramento.txt`, reaproveitada na conferência da
Regionalização. Uma única leitura de `localizadores_monitoramento.txt`
fornece a Despesa Realizada Total para IMRS e Regionalização e as parcelas de
Investimento e Outros para o Desempenho. Os produtos ficam na mesma pasta do ano.

## Despesa de Pessoal e Auxílios

```powershell
poetry run python -m src.pessoal.gerar --ano 2026 --bimestre 3
```

O comando lê o QDD Fiscal, a exportação do BO e o cadastro de ações do
SIGPlan do bimestre. Grava a Tabela 12 em
`outputs/2026/3bim_2026_15_tab_12_pessoal_auxilios.xlsx`.
O manifesto e os Parquets com as despesas elegíveis ficam na subpasta
`execucoes/` do mesmo destino. Os argumentos `--qdd`, `--bo`, `--acoes`
e `--saida` permitem indicar outras entradas ou outro destino.

## Texto do RIM Geral

Depois de publicar os demonstrativos, o comando abaixo reúne a redação das
seções 2.1 a 2.5 disponíveis para o período em um Markdown na pasta do ano.
Cada seção usa a memória do seu demonstrativo. A opção de rodada permite
apontar diretamente para uma pasta com manifesto e pode ser repetida.

```powershell
poetry run python -m src.texto_rim --ano 2026 --bimestre 3
```

O Word do IMRS inclui a redação da seção 2.4, as tabelas e os mapas 6 e 7.
Os avisos editoriais aparecem como [REVISAR] junto ao trecho correspondente.

## Pacotes de execução

O comando principal e os demonstrativos avulsos geram um pacote em
`outputs/<ano>/execucoes/<ano>_<bimestre>bim/<id>/`. Com `--saida`, a pasta `execucoes`
fica na pasta escolhida, ou ao lado do Excel no caso do comando principal.
Cada pacote tem `produtos/`, `memorias/` e `manifesto.json`, que registra fontes,
hashes, versões, período, avisos de conciliação e os arquivos entregues. A rodada
somente é publicada depois que todos os demonstrativos selecionados terminam.

Depois da publicação, os arquivos finais aparecem diretamente em `outputs/<ano>/`
ou na pasta escolhida com `--saida`. O nome começa pelo bimestre e ano e segue
com a posição no RIM. Por exemplo, `3bim_2026_05_map_01_regionalizacao.png`.
Uma planilha aberta pode impedir a substituição da cópia. Nesse caso, consulte o pacote concluído.
Use o manifesto como referência para conferir quais arquivos pertencem à mesma
rodada. As cópias usam a mesma lista de arquivos do manifesto.

Depois de publicar uma nova rodada, o sistema limpa pacotes concluídos
anteriores do mesmo bimestre e conjunto de demonstrativos. Para guardar uma
entrega ou uma referência de conferência, crie um arquivo vazio chamado
PRESERVAR dentro da pasta que contém o manifesto, antes da próxima execução.
Rodadas que falham antes da publicação preservam os pacotes anteriores.

Os cinco mapas regionais reutilizam a união das geometrias entre bimestres
quando a malha projetada, os vínculos e os nomes das regiões coincidem. O cache
local fica em `data/cache/geometrias-regionais/`. Se estiver ausente, ilegível
ou incompatível, a Regionalização recalcula a união. A pasta pode ser apagada
para recuperar espaço; os indicadores de cada bimestre são sempre recalculados.

## Testes de regressão

Os testes rápidos usam dados sintéticos:

```powershell
poetry run python -m unittest discover -s tests
```

Para uma conferência completa com os dados locais, guarde uma rodada de referência
e gere outra para o mesmo período com as mesmas fontes e demonstrativos. Passe as
duas pastas que contêm `manifesto.json` ao comparador:

```powershell
poetry run python -m tests.comparar_rodadas <pasta-da-referencia> <pasta-da-nova-rodada>
```

O comparador verifica os hashes de integridade, as fontes e os avisos. Compara
valores e formatos do Excel, conteúdo e estilos do Word, os PNGs e os dados dos
Parquets. Rode as duas execuções com as mesmas versões de bibliotecas e fontes
tipográficas para a comparação binária dos mapas e gráficos.

## Limpeza de código e arquivos gerados

O fluxo antigo de conversão genérica (`src.preparar_dados` e execução direta de `src.preparar`) foi removido. Use os comandos dos blocos descritos acima; eles leem as bases brutas e registram os DataFrames realmente usados no cálculo.

O registro da limpeza de 17/12/2026 está em [docs/limpeza-2026-12-17.md](docs/limpeza-2026-12-17.md). Caches Python e análises Graphify são regeneráveis. Resultados de bimestres distintos, memórias de cálculo, referências metodológicas e entradas da seção de Pessoal foram mantidos.
