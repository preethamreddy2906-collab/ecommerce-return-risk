import pandas as pd
import numpy as np

from .model import categorical_columns,training_columns,model

def preprocess_features(features: dict):
    cleaned = {}
    for k, v in features.items():
        if k in categorical_columns and isinstance(v, str):
            cleaned[k] = v.replace(" ", "_")
        else:
            cleaned[k] = v

    df = pd.DataFrame([cleaned])
    df = pd.get_dummies(
        df,
        columns=categorical_columns,
        drop_first=False,
    )

    expected_cols = list(getattr(model, "feature_names_in_", training_columns))
    df = df.reindex(
        columns=expected_cols,
        fill_value=0,
    ).fillna(0)
    return df


def predict_return(features: dict):
    x = preprocess_features(features)
    prediction = model.predict(x)
    prob = model.predict_proba(x)[0][1]

    return {
        "prediction": int(prediction[0]),
        "return_prob": round(float(prob), 4)
    }
