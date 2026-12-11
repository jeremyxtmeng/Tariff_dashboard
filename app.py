from pathlib import Path

import pandas as pd
import plotly.express as px
import pyarrow.parquet as pq
import streamlit as st

DATA = Path(__file__).resolve().parent / "data" / "duty_table.parquet"

st.set_page_config(page_title="US Tariff Rates", layout="wide")


@st.cache_data
def load_options() -> pd.DataFrame:
    """Unique (hs10, cat, iso) combinations for the selectors."""
    return (
        pq.read_table(DATA, columns=["iso", "hs10", "cat"])
        .to_pandas()
        .drop_duplicates()
        .reset_index(drop=True)
    )


@st.cache_data
def load_series(iso: str, hs10: str) -> pd.DataFrame:
    """Read only the rows for one iso/hs10 pair (filter is pushed down to Parquet)."""
    return (
        pq.read_table(DATA, filters=[("iso", "==", iso), ("hs10", "==", hs10)])
        .to_pandas()
        .sort_values("date")
    )


st.title("US Tariff Rates by HS Code and Country")

options = load_options()

with st.sidebar:
    st.header("Filters")
    hs_labels = (
        options[["hs10", "cat"]].drop_duplicates("hs10").sort_values("hs10")
        .assign(label=lambda d: d["hs10"] + " — " + d["cat"].fillna(""))
    )
    hs_default = hs_labels.index[hs_labels["hs10"] == "9018199530"]
    hs_label = st.selectbox(
        "HS10 code",
        hs_labels["label"],
        index=int(hs_labels.index.get_loc(hs_default[0])) if len(hs_default) else 0,
    )
    hs10 = hs_label.split(" — ")[0]

    isos = sorted(options.loc[options["hs10"] == hs10, "iso"].unique())
    iso = st.selectbox("Country (ISO)", isos, index=isos.index("CN") if "CN" in isos else 0)

df = load_series(iso, hs10)

if df.empty:
    st.warning("No data for this selection.")
    st.stop()

latest = df.iloc[-1]
c1, c2, c3 = st.columns(3)
c1.metric("Column 1 duty (latest)", f"{latest['col1_duty']:.1%}")
c2.metric("Temporary duty (latest)", f"{latest['temporary_duty']:.1%}")
c3.metric("Total duty (latest)", f"{latest['total_duty']:.1%}")

long = df.melt(
    id_vars="date",
    value_vars=["col1_duty", "temporary_duty"],
    var_name="Duty type",
    value_name="Rate",
).replace({"Duty type": {"col1_duty": "Column 1", "temporary_duty": "Temporary"}})

fig = px.line(
    long, x="date", y="Rate", color="Duty type", line_shape="hv", markers=True,
    title=f"{hs10} · {iso} · {latest['cat']}",
)
fig.update_layout(yaxis_tickformat=".0%", xaxis_title="Date", yaxis_title="Tariff rate",
                  hovermode="x unified")
st.plotly_chart(fig, width="stretch")

st.subheader("Data")
table = df[["date", "iso", "hs10", "cat", "col1_duty", "temporary_duty", "total_duty", "sources"]].copy()
table["date"] = table["date"].dt.strftime("%Y-%m-%d")
st.dataframe(
    table.sort_values("date", ascending=False),
    width="stretch",
    hide_index=True,
    column_config={
        "col1_duty": st.column_config.NumberColumn("Column 1", format="percent"),
        "temporary_duty": st.column_config.NumberColumn("Temporary", format="percent"),
        "total_duty": st.column_config.NumberColumn("Total", format="percent"),
        "sources": st.column_config.TextColumn("Sources (HTS ch.99 → rate)", width="large"),
    },
)
st.download_button("Download CSV", table.to_csv(index=False), f"tariff_{hs10}_{iso}.csv", "text/csv")
