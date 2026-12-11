Put the six files the participants send back here: `ratings_P01.csv` … `ratings_P06.csv`.
`analysis/run_analysis.py` reads them, checks them, converts the A/B labels to original/modified,
and writes `data/human_scores.csv`. The files contain participant IDs only, never names.
