from sklearn.impute import SimpleImputer

from .prepare import NUMERIC, build_listings


# Fills each missing price or bedrooms value with the median of the training data.
# Also adds a 0/1 column per filled column that says whether the value was missing.
def fill_missing():
    return SimpleImputer(strategy="median", add_indicator=True)


if __name__ == "__main__":
    june, _ = build_listings("build")
    september, _ = build_listings("test")
    imputer = fill_missing().fit(june[NUMERIC])

    print("Medians learned from June:", dict(zip(NUMERIC, imputer.statistics_.round(2).tolist())))
    print("Columns after imputation:", list(imputer.get_feature_names_out()))
    for name, listings in (("June", june), ("September", september)):
        filled = imputer.transform(listings[NUMERIC])
        print(f"{name}: {listings[NUMERIC].isna().sum().sum()} gaps before, "
              f"{int((filled != filled).sum())} after")

    row = june[june["price"].isna()].iloc[[0]]
    print("Example before:", row[NUMERIC].to_dict("records")[0])
    print("Example after: ", dict(zip(imputer.get_feature_names_out(), imputer.transform(row[NUMERIC])[0].tolist())))