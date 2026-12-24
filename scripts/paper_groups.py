"""Assign every coded paper to one of the seven corpus groups used in the review (writes paper_groups.csv).
Folders map directly; the two mixed batches (sd, sd2) are assigned by their scope, listed explicitly below."""
import sys
from pathlib import Path
import pandas as pd

HERE = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "data"
FOLDER = {"cold_plate": "Cold plate", "cp2": "Cold plate", "pcm": "PCM", "imm": "Immersion", "ml": "ML thermal",
          "mlb": "ML-BTMS", "ageing": "Ageing", "tr": "Thermal runaway"}
MIXED = {  # sd / sd2 papers: liquid, air or refrigerant cooling -> Cold plate; PCM and hybrid PCM -> PCM
    "10-01_Bhattacharyya_2026": "Cold plate", "10-04_Kwon_2026": "Cold plate", "10-13_Carvalho_2026": "Cold plate",
    "10-09_Zhao_2026": "Ageing", "10-12_Mohammed_2026": "Review",
}
P = pd.read_csv(HERE / "btms_deep_papers.csv", keep_default_na=False)
P["folder"] = P.id.str.split(":").str[0]
P["paper"] = P.id.str.split(":", n=1).str[1]
P["group"] = [FOLDER.get(f) or MIXED.get(p, "PCM") for f, p in zip(P.folder, P.paper)]
P[["paper", "folder", "group"]].to_csv(HERE / "paper_groups.csv", index=False)
print(P.group.value_counts().to_string(), "\ntotal", len(P))
