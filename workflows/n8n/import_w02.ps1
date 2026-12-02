$ErrorActionPreference='Stop'
$workflow='E:\Hari\personal_ai_core\workflows\n8n\W02_Lumira_Source_Reconciliation_View.json'
Get-Content -Raw $workflow | ConvertFrom-Json | Out-Null
Write-Output 'JSON_VALID'
docker cp $workflow lumira-n8n:/tmp/W02_Lumira_Source_Reconciliation_View.json
docker exec lumira-n8n n8n import:workflow --input=/tmp/W02_Lumira_Source_Reconciliation_View.json
