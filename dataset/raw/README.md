# Dataset Folder

Place the Employment Scam Aegean Dataset (EMSCAD) CSV file here:

```
dataset/raw/fake_job_postings.csv
```

Download sources:
- Kaggle: https://www.kaggle.com/datasets/shivamb/real-or-fake-fake-jobposting-prediction
- Official EMSCAD page (University of the Aegean): http://emscad.samos.aegean.gr/

Once placed, run from the repository root:

```powershell
python -m training.compare_models
python -m training.train_model
```
