"""Buğday verim tahmini (FAO / Kaggle "Crop Yield Prediction Dataset").

notebooks/bugday_verim_tahmini.ipynb'deki deneyin yeniden çalıştırılabilir hali.

    python -m tarim_radar.verim_modeli                     # repodaki data/archive_a/yield_df.csv
    python -m tarim_radar.verim_modeli yield_df.csv        # Kaggle'ın ham dosyası
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GridSearchCV, GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.svm import SVR

SAYISAL = ["Year", "average_rain_fall_mm_per_year", "pesticides_tonnes", "avg_temp"]
EGITIM_SON_YIL = 2008


def temizle(df: pd.DataFrame) -> pd.DataFrame:
    """Buğdayı filtreler, tekrarları kaldırır, ülke-yıl başına tek satıra indirir.

    Ham veride aynı ülke-yıl birden çok satırda yalnızca sıcaklığı farklı olarak tekrar ediyor;
    düzeltilmezse aynı verim hem eğitim hem test setine düşer (veri sızıntısı).
    """
    df = df.drop(columns=["Unnamed: 0"], errors="ignore")
    df = df[df["Item"] == "Wheat"].drop_duplicates()
    df = (df.groupby(["Area", "Year"], as_index=False)
            .agg({"hg/ha_yield": "first", "average_rain_fall_mm_per_year": "first",
                  "pesticides_tonnes": "first", "avg_temp": "mean"}))
    df["verim_kg_ha"] = df["hg/ha_yield"] / 10
    return df


def on_isleme(ulke: bool = True) -> ColumnTransformer:
    adimlar = [("sayi", StandardScaler(), SAYISAL)]
    if ulke:
        adimlar.append(("ulke", OneHotEncoder(handle_unknown="ignore"), ["Area"]))
    return ColumnTransformer(adimlar)


def bol(df: pd.DataFrame):
    egitim, test = df[df["Year"] <= EGITIM_SON_YIL], df[df["Year"] > EGITIM_SON_YIL]
    X = lambda d: d[SAYISAL + ["Area"]]
    return egitim, test, X(egitim), X(test), egitim["verim_kg_ha"] / 1000, test["verim_kg_ha"] / 1000


def olc(y, t) -> dict:
    return {"MAE (kg/ha)": mean_absolute_error(y, t) * 1000,
            "RMSE (kg/ha)": float(np.sqrt(mean_squared_error(y, t))) * 1000,
            "R²": r2_score(y, t)}


def karsilastir(df: pd.DataFrame, ulke: bool = True) -> pd.DataFrame:
    egitim, _, X_tr, X_te, y_tr, y_te = bol(df)
    modeller = {
        "Baseline (ortalama)": DummyRegressor(),
        "Linear Regression": LinearRegression(),
        "Random Forest": RandomForestRegressor(n_estimators=300, random_state=42, n_jobs=-1),
        "SVR (C=10)": SVR(kernel="rbf", C=10),
    }
    satirlar = []
    for ad, m in modeller.items():
        t = Pipeline([("on", on_isleme(ulke)), ("m", m)]).fit(X_tr, y_tr).predict(X_te)
        satirlar.append({"Model": ad, **olc(y_te, t)})
    gs = svr_ayarla(X_tr, y_tr, egitim["Year"], ulke)
    satirlar.append({"Model": f"SVR (GridSearch {gs.best_params_})", **olc(y_te, gs.predict(X_te))})
    return pd.DataFrame(satirlar).round(3)


def svr_ayarla(X, y, yillar, ulke: bool = True) -> GridSearchCV:
    izgara = {"m__C": [1, 10, 100], "m__epsilon": [0.05, 0.1, 0.3], "m__gamma": ["scale", 0.01, 0.05]}
    gs = GridSearchCV(Pipeline([("on", on_isleme(ulke)), ("m", SVR(kernel="rbf"))]), izgara,
                      cv=GroupKFold(n_splits=5), scoring="neg_mean_absolute_error", n_jobs=-1)
    return gs.fit(X, y, groups=yillar)


def basit_yontemler(df: pd.DataFrame) -> pd.DataFrame:
    egitim, test, *_ = bol(df)
    tahminler = {
        "Basit: ülke ortalaması": test["Area"].map(egitim.groupby("Area")["verim_kg_ha"].mean()),
        "Basit: son bilinen yıl": test["Area"].map(egitim.sort_values("Year").groupby("Area")["verim_kg_ha"].last()),
    }
    satirlar = []
    for ad, t in tahminler.items():
        m = t.notna()
        satirlar.append({"Model": ad, **olc(test.loc[m, "verim_kg_ha"] / 1000, t[m] / 1000)})
    return pd.DataFrame(satirlar).round(3)


VARSAYILAN = Path(__file__).resolve().parent.parent / "data" / "archive_a" / "yield_df.csv"


def main(yol: str | Path = VARSAYILAN) -> None:
    df = pd.read_csv(yol)
    if "Item" in df.columns:   # ham Kaggle dosyası verildiyse önce temizle
        df = temizle(df)
    print(f"Temiz veri: {len(df)} satır, {df['Area'].nunique()} ülke\n")
    print(pd.concat([karsilastir(df), basit_yontemler(df)]).to_string(index=False))
    print("\nÜlke bilgisi olmadan:")
    print(karsilastir(df, ulke=False).to_string(index=False))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else VARSAYILAN)
