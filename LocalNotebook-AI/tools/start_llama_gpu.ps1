param(
    [ValidateRange(0, 99)]
    [int]$GpuLayers = 99,

    [ValidateSet(2048, 4096, 8192)]
    [int]$ContextSize = 4096
)

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$LlamaServer = Join-Path $ProjectRoot "tools\llama-new\llama-server.exe"
$Model = Join-Path $ProjectRoot "models\llm\Qwen3-4B\Qwen3-4B-Q4_K_M.gguf"

if (-not (Test-Path $LlamaServer)) {
    throw "llama-server introuvable: $LlamaServer"
}

if (-not (Test-Path $Model)) {
    throw "Modele introuvable: $Model"
}

& $LlamaServer `
    --model $Model `
    --host 127.0.0.1 `
    --port 8080 `
    -c $ContextSize `
    --n-gpu-layers $GpuLayers `
    --jinja `
    --parallel 1
