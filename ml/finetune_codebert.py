"""Fine-tune CodeBERT on the same task and project split as train.py. Run on a free Colab GPU:

pip install transformers datasets accelerate scikit-learn openpyxl
python finetune_codebert.py PyresBugs.xlsx
"""

import sys

import numpy as np
import pandas as pd
from datasets import Dataset
from sklearn.model_selection import GroupShuffleSplit
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    Trainer,
    TrainingArguments,
    set_seed,
)

set_seed(42)
data = pd.read_excel(sys.argv[1]).dropna(subset=["Faulty Code", "Fault Free Code", "Project"])
data = data[data["Faulty Code"] != data["Fault Free Code"]].reset_index(drop=True)
train, test = next(
    GroupShuffleSplit(1, test_size=0.2, random_state=42).split(data, groups=data["Project"])
)
name = "microsoft/codebert-base"
tokenizer = AutoTokenizer.from_pretrained(name)


def build(rows):
    swap = np.random.default_rng(42).integers(0, 2, len(rows))  # label: which one is buggy
    a = [
        r["Fault Free Code"] if s else r["Faulty Code"]
        for (_, r), s in zip(rows.iterrows(), swap, strict=True)
    ]
    b = [
        r["Faulty Code"] if s else r["Fault Free Code"]
        for (_, r), s in zip(rows.iterrows(), swap, strict=True)
    ]
    encoded = tokenizer(
        [str(x) for x in a],
        [str(x) for x in b],
        truncation=True,
        max_length=512,
        padding="max_length",
    )
    return Dataset.from_dict({**encoded, "labels": swap.tolist()})


trainer = Trainer(
    model=AutoModelForSequenceClassification.from_pretrained(name, num_labels=2),
    args=TrainingArguments(
        "codebert-out",
        num_train_epochs=3,
        per_device_train_batch_size=16,
        learning_rate=2e-5,
        save_strategy="no",
        report_to="none",
        seed=42,
    ),
    train_dataset=build(data.iloc[train]),
)
trainer.train()
out = trainer.predict(build(data.iloc[test]))
length = data.iloc[test]["Faulty Code"].str.len() < data.iloc[test]["Fault Free Code"].str.len()
print("test pairs:", len(test))
print("CodeBERT accuracy:", round(float((out.predictions.argmax(1) == out.label_ids).mean()), 3))
print("shorter-is-buggy baseline:", round(float(length.mean()), 3))
