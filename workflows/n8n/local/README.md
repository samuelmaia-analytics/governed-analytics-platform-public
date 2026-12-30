# Local n8n demonstration

Runs the governed pipeline on n8n, on your computer, with the public Olist files
from Kaggle. It has no paid service. The schedule works only while the computer
and the container are on.

## What it does

1. Checks that the eight source files used by the build are present.
2. Builds the analytical table and runs the data quality checks.
3. Stops with an error if any quality check fails.
4. Classifies the columns under LGPD, scores the privacy risk and writes the
   governance documents.
5. Records the result. A second workflow records failures.

Nothing is published. With the Olist files, the risk step returns `blocked` as its
publication recommendation, which is expected for the table at item level.

## Run it

You need Docker and the
[Olist dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)
(CC BY-NC-SA 4.0), unzipped in a folder of your own. From the repository root, in
PowerShell:

```powershell
$env:OLIST_RAW_DIR = "C:/path/to/olist"
$c = "workflows/n8n/local/compose.yml"
docker compose -f $c build
docker compose -f $c run --rm n8n import:workflow --input=workflows/n8n/local/error_handler.json
docker compose -f $c run --rm n8n import:workflow --input=workflows/n8n/local/pipeline.json
docker compose -f $c run --rm n8n publish:workflow --id=gapLocalErrors1
docker compose -f $c run --rm n8n publish:workflow --id=gapLocalPipeline
docker compose -f $c up -d
```

Import before `up`: n8n creates its database on the first command, and an import
sent while it starts can be lost.

Open <http://localhost:5678>, create the local account that n8n asks for, open
**GAP Local Pipeline** and select **Execute workflow**. Failures of manual
executions appear on the screen; the error workflow handles scheduled ones.

```powershell
docker compose -f $c exec n8n cat logs/pipeline_execution_logs.csv
docker compose -f $c stop
```

## Safety

- The editor is reachable only from this computer (`127.0.0.1`).
- `Execute Command` runs shell commands inside the container. n8n 2 blocks it by
  default; `compose.yml` allows it for this demonstration. Do not expose this
  instance to a network.
- The source files are mounted read-only and are not copied into the image.
- Each build uses a throwaway pseudonymization key, so pseudonyms change between
  executions.
- Telemetry, version notifications and templates are off.

## Evidence

Four executions started by the schedule are recorded in
[`evidence/executions.json`](evidence/executions.json), with step durations and
totals only. In the fourth, 50 defects were added on purpose to a copy of the
items file, and the build set those rows aside in Quarantine.

![Successful execution](evidence/success.png)

![Execution stopped by a failed quality check](evidence/quality_failure.png)
