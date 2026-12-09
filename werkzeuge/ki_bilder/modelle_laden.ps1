# Lädt die drei Dateien für Z-Image Turbo (ca. 19,3 GB) in den models-Ordner von ComfyUI.
# Aufruf:  powershell -ExecutionPolicy Bypass -File modelle_laden.ps1 [-ModelsOrdner "D:\ComfyUI\models"]
# Abgebrochene Downloads werden beim nächsten Aufruf fortgesetzt (curl -C -). Kein Hugging-Face-Konto nötig (Apache 2.0).
param([string]$ModelsOrdner = "")

if (-not $ModelsOrdner) {
    $kandidaten = @(
        "$env:USERPROFILE\Documents\ComfyUI\models",
        "$env:LOCALAPPDATA\Comfy-Desktop\ComfyUI-Shared\models",
        "$env:USERPROFILE\ComfyUI-Shared\models",
        "$env:USERPROFILE\ComfyUI\models"
    )
    $ModelsOrdner = $kandidaten | Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $ModelsOrdner) { Write-Error "models-Ordner von ComfyUI nicht gefunden. Bitte mit -ModelsOrdner angeben."; exit 1 }
}
Write-Host "models-Ordner: $ModelsOrdner"

$basis = "https://huggingface.co/Comfy-Org/z_image_turbo/resolve/main/split_files"
$dateien = @(
    @{ url = "$basis/diffusion_models/z_image_turbo_bf16.safetensors"; ziel = "diffusion_models\z_image_turbo_bf16.safetensors" },
    @{ url = "$basis/text_encoders/qwen_3_4b.safetensors";             ziel = "text_encoders\qwen_3_4b.safetensors" },
    @{ url = "$basis/vae/ae.safetensors";                              ziel = "vae\ae.safetensors" }
)

$frei = (Get-PSDrive -Name (Split-Path $ModelsOrdner -Qualifier).TrimEnd(':')).Free / 1GB
Write-Host ("Freier Speicher auf dem Laufwerk: {0:N0} GB (benötigt: ca. 20 GB für Modelle + 2 GB für Bilder)" -f $frei)
if ($frei -lt 22) { Write-Warning "Wahrscheinlich zu wenig Platz." }

foreach ($d in $dateien) {
    $pfad = Join-Path $ModelsOrdner $d.ziel
    New-Item -ItemType Directory -Force -Path (Split-Path $pfad) | Out-Null
    Write-Host "`n>> $($d.ziel)"
    curl.exe -L --fail --retry 5 -C - -o "$pfad" "$($d.url)"
    if ($LASTEXITCODE -ne 0) { Write-Error "Download fehlgeschlagen: $($d.url)"; exit 1 }
}
Write-Host "`nFertig. ComfyUI neu starten, damit es die Modelle findet."
