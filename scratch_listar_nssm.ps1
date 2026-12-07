# Rode este script DENTRO da VPS (RDP/console), como Administrador.
# Ele lista todos os serviços gerenciados pelo NSSM e mostra pasta/executável/parametros.

Get-ChildItem "HKLM:\SYSTEM\CurrentControlSet\Services" | ForEach-Object {
    $svcPath = $_.PSPath
    $imagePath = (Get-ItemProperty $svcPath -ErrorAction SilentlyContinue).ImagePath
    if ($imagePath -match "nssm") {
        $nome = $_.PSChildName
        $params = Get-ItemProperty "$svcPath\Parameters" -ErrorAction SilentlyContinue
        [PSCustomObject]@{
            Servico      = $nome
            Executavel   = $params.Application
            Pasta        = $params.AppDirectory
            Argumentos   = $params.AppParameters
            Status       = (Get-Service -Name $nome -ErrorAction SilentlyContinue).Status
        }
    }
} | Format-List
