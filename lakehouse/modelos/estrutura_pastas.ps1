# estrutura_pastas.ps1 — modelo da skill /lakehouse
# Origem: estrutura de C:\Dashboard_Lakehouse (commit 6a3b3c8).
# Uso: rode no terminal do VS Code (PowerShell), na pasta onde o projeto vai morar. Troque MEU_PROJETO.
# Cada bloco tem uma frase dizendo por que existe.

# 1. Pasta do projeto e git: o histórico começa limpo, antes de qualquer dado entrar.
New-Item -ItemType Directory -Force C:\MEU_PROJETO | Out-Null
Set-Location C:\MEU_PROJETO
git init

# 2. Ambiente virtual: as versões das bibliotecas ficam presas a este projeto, sem misturar com outros.
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip

# 3. Pastas de código: uma por camada, para cada regra ter um lugar só.
New-Item -ItemType Directory -Force src\bronze, src\silver, src\gold, scripts, tests, docs\validacao, notebooks | Out-Null
New-Item -ItemType Directory -Force sql\silver, sql\gold\base, sql\gold\metrics, sql\gold\export, contracts | Out-Null
# __init__.py vazios: deixam rodar "python -m src.bronze.ingest" a partir da raiz.
New-Item -ItemType File -Force src\__init__.py, src\bronze\__init__.py, src\silver\__init__.py, src\gold\__init__.py, tests\__init__.py | Out-Null

# 4. Pastas de dados (ficam FORA do git): bruto, lake e exportação nunca são versionados.
New-Item -ItemType Directory -Force data\raw, lake, export | Out-Null

# 5. Arquivos-base copiados da skill: o código comum, o config de exemplo e o .gitignore.
$skill = "$env:USERPROFILE\.claude\skills\lakehouse\modelos"
Copy-Item "$skill\gitignore.txt" .gitignore
Copy-Item "$skill\requirements.txt" requirements.txt
Copy-Item "$skill\config.example.yaml" config.example.yaml
Copy-Item "$skill\comum.py" src\comum.py
Copy-Item "$skill\bronze_ingest.py" src\bronze\ingest.py
Copy-Item "$skill\silver_build.py" src\silver\build.py
Copy-Item "$skill\pipeline.py" src\pipeline.py
Copy-Item "$skill\registro_rodadas.py" src\registro_rodadas.py
Copy-Item "$skill\espiar.py" scripts\espiar.py
Copy-Item "$skill\tests\*.py" tests\
Copy-Item "$skill\sql\dim_exemplo.sql" sql\silver\dim_entity.sql     # renomeie para a entidade do projeto
Copy-Item "$skill\sql\fact_exemplo.sql" sql\silver\fact_orders.sql   # idem (e ajuste o config.example.yaml)
Copy-Item "$skill\CLAUDE_projeto.md" CLAUDE.md
Copy-Item "$skill\decisoes_modelo.md" docs\decisoes_arquitetura.md

# 6. config.yaml de verdade (fora do git): é o config.example.yaml com os caminhos desta máquina.
Copy-Item config.example.yaml config.yaml

# 7. Dependências com versão travada: o mesmo resultado hoje e daqui a seis meses.
pip install -r requirements.txt
# Depois que tudo funcionar, trave também as transitivas (ver referencias/pipeline_e_ferramentas.md):
#   pip freeze | Set-Content -Encoding ascii constraints.txt
# (no PowerShell 5, "pip freeze > arquivo" grava em UTF-16 e o pip não consegue ler depois)

# 8. Primeira conferência: o git não pode enxergar data\, lake\, export\, venv\ nem config.yaml.
git status --short
