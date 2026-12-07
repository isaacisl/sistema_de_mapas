# Rode este script DENTRO da VPS, como Administrador, a partir da pasta do repositorio
# (a mesma pasta que aparece como "AppDirectory" no nssm dump MapaCNM).
#
# O que ele faz: para o servico -> git pull -> atualiza dependencias -> sobe o servico de novo.

$ErrorActionPreference = "Stop"
$Servico = "MapaCNM"

Write-Host "Parando servico $Servico..."
nssm stop $Servico

Write-Host "Atualizando codigo (git pull)..."
git pull

Write-Host "Atualizando dependencias (pip install)..."
# Ajuste o caminho do python/venv se voce usa um ambiente virtual, ex:
# .\venv\Scripts\pip.exe install -r requirements.txt
pip install -r requirements.txt

Write-Host "Subindo servico $Servico..."
nssm start $Servico

Write-Host "Status do servico:"
Get-Service -Name $Servico
