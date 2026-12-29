#!/usr/bin/env bash
# Run from a fresh checkout of ARJUN-0402/RetailSync-AI at 8df2882.
# This regenerates local artifacts. Use an empty destination.
set -eu
dest="${1:?Supply a new directory for the isolated baseline}"
test "$(git rev-parse HEAD)" = 8df28829d8dac760f640046e65cc8894637845c1
mkdir "$dest"
mkdir -p "$dest"/{data/raw,data/processed,database,models}
cp -r src dashboard tests pyproject.toml docs "$dest/"
cp database/*.sql "$dest/database/"
cd "$dest"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 LOKY_MAX_CPU_COUNT=2
python - <<'PY'
from src.data import generate_dataset as g
g.NUM_PRODUCTS=12
g.DAYS=365
g.dates=g.dates[-g.DAYS:]
g.start_date=g.dates[0]
g.generate()
PY
for name in data.ingest database.init_db features.feature_engineering forecasting.demand_forecaster forecasting.forecast_pipeline inventory.inventory_intelligence inventory.load_alerts anomaly.anomaly_detection clustering.segmentation clustering.warehouse_optimization;do
 echo Running $name
 python -m src.$name
done
echo "Run python -m pytest tests -q inside the new directory."
