"""
Dashboard BigData Commerce Analytics — TP3 (Sup de Vinci B2)
Lit UNIQUEMENT les datasets Parquet pseudonymisés (aucun identifiant direct, aucune clé).

Lancement :
    pip install pandas streamlit plotly pyarrow
    streamlit run app_streamlit.py
"""
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

DATA_DIR = Path("data/analytics")
st.set_page_config(page_title="BigData Commerce Analytics", page_icon="📊", layout="wide")


@st.cache_data
def charger():
    cmd = pd.read_parquet(DATA_DIR / "commandes_pseudo.parquet")
    pay = pd.read_parquet(DATA_DIR / "paiements_pseudo.parquet")
    cmd["order_date"] = pd.to_datetime(cmd["order_date"], errors="coerce")
    pay["payment_date"] = pd.to_datetime(pay["payment_date"], errors="coerce")
    pay["amount"] = pd.to_numeric(pay["amount"], errors="coerce")
    cmd["discounted_line_total"] = pd.to_numeric(cmd["discounted_line_total"], errors="coerce")
    return cmd.dropna(subset=["order_date"]), pay.dropna(subset=["payment_date", "amount"])


try:
    cmd, pay = charger()
except FileNotFoundError:
    st.error("Datasets introuvables : exécute d'abord le notebook atelier_jour3.ipynb (export Parquet dans data/analytics/).")
    st.stop()

STATUTS = ["PAID", "REFUSED", "PENDING"]
COULEURS = {"PAID": "#27AE60", "REFUSED": "#C0392B", "PENDING": "#F39C12"}

# ----------------------------- Barre latérale : navigation + filtres
st.sidebar.title("📊 Navigation")
vue = st.sidebar.radio("Vue", ["Vue d'ensemble", "CA par catégorie", "Encaissements mensuels",
                               "Top 10 clients", "Statuts & exploration"])

st.sidebar.markdown("---")
st.sidebar.subheader("Filtres")
dmin, dmax = pay["payment_date"].min().date(), pay["payment_date"].max().date()
periode = st.sidebar.date_input("Période de paiement", (dmin, dmax), min_value=dmin, max_value=dmax)
if isinstance(periode, tuple) and len(periode) == 2:
    d1, d2 = pd.Timestamp(periode[0]), pd.Timestamp(periode[1])
    pay_f = pay[(pay["payment_date"] >= d1) & (pay["payment_date"] <= d2)]
    cmd_f = cmd[(cmd["order_date"] >= d1) & (cmd["order_date"] <= d2)]
else:
    pay_f, cmd_f = pay, cmd

categories = sorted(cmd["category"].dropna().unique())
cats_sel = st.sidebar.multiselect("Catégories (vue CA)", categories, default=categories)
cmd_f = cmd_f[cmd_f["category"].isin(cats_sel)]

paid = pay_f[pay_f["payment_status"] == "PAID"]

st.title("BigData Commerce Analytics")
st.caption("Données **simulées** à des fins pédagogiques et **pseudonymisées** (HMAC-SHA256). "
           "Règles : CA = somme de `discounted_line_total` ; encaissements = paiements PAID uniquement.")

# ----------------------------- Vues
if vue == "Vue d'ensemble":
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("CA des commandes", f"{cmd_f['discounted_line_total'].sum():,.0f}")
    c2.metric("Encaissements (PAID)", f"{paid['amount'].sum():,.0f}")
    c3.metric("Nombre de paniers", f"{pay_f['cart_id'].nunique():,}")
    taux = (pay_f["payment_status"] == "PAID").mean() if len(pay_f) else 0
    c4.metric("Taux de paiements acceptés", f"{taux:.1%}")

    g1, g2 = st.columns(2)
    stat = pay_f.groupby("payment_status").size().reindex(STATUTS, fill_value=0).reset_index(name="nombre")
    g1.plotly_chart(px.pie(stat, names="payment_status", values="nombre", hole=.45,
                           color="payment_status", color_discrete_map=COULEURS,
                           title="Répartition des statuts de paiement"), use_container_width=True)
    mois = (paid.assign(mois=paid["payment_date"].dt.to_period("M").dt.to_timestamp())
                .groupby("mois", as_index=False)["amount"].sum())
    g2.plotly_chart(px.line(mois, x="mois", y="amount", markers=True,
                            labels={"mois": "Mois", "amount": "Montant encaissé"},
                            title="Encaissements mensuels (PAID)"), use_container_width=True)

elif vue == "CA par catégorie":
    ca = (cmd_f.groupby("category", as_index=False)["discounted_line_total"].sum()
               .sort_values("discounted_line_total"))
    st.plotly_chart(px.bar(ca, x="discounted_line_total", y="category", orientation="h",
                           labels={"discounted_line_total": "Chiffre d'affaires", "category": "Catégorie"},
                           title="Chiffre d'affaires par catégorie", height=650), use_container_width=True)
    st.dataframe(ca.sort_values("discounted_line_total", ascending=False), use_container_width=True)

elif vue == "Encaissements mensuels":
    mois = (paid.assign(mois=paid["payment_date"].dt.to_period("M").dt.to_timestamp())
                .groupby("mois", as_index=False).agg(montant=("amount", "sum"), paiements=("amount", "size")))
    st.plotly_chart(px.line(mois, x="mois", y="montant", markers=True,
                            labels={"mois": "Mois de paiement", "montant": "Montant encaissé"},
                            title="Évolution mensuelle des encaissements (PAID)"), use_container_width=True)
    st.dataframe(mois, use_container_width=True)
    st.info("Les dates sont synthétiques : la saisonnalité n'a pas de valeur métier réelle.")

elif vue == "Top 10 clients":
    n = st.slider("Nombre de clients", 5, 20, 10)
    top = (paid.groupby("user_id_pseudo", as_index=False)["amount"].sum()
               .sort_values("amount", ascending=False).head(n).sort_values("amount"))
    st.plotly_chart(px.bar(top, x="amount", y="user_id_pseudo", orientation="h",
                           labels={"amount": "Montant payé (PAID)", "user_id_pseudo": "Client pseudonymisé"},
                           title=f"Top {n} clients pseudonymisés", height=500), use_container_width=True)
    st.caption(f"Ces {n} clients représentent {100 * top['amount'].sum() / max(paid['amount'].sum(), 1):.1f} % des encaissements.")

else:
    st.subheader("Répartition des statuts de paiement")
    synth = (pay_f.groupby("payment_status").agg(nombre=("payment_id", "count"), montant=("amount", "sum"))
                  .reindex(STATUTS).fillna(0).reset_index())
    synth["part_%"] = (100 * synth["nombre"] / synth["nombre"].sum()).round(1) if synth["nombre"].sum() else 0
    a, b = st.columns(2)
    a.dataframe(synth, use_container_width=True)
    b.plotly_chart(px.bar(synth, x="payment_status", y="montant", color="payment_status",
                          color_discrete_map=COULEURS, title="Montant par statut"), use_container_width=True)

    st.subheader("Exploration des paiements")
    statuts_sel = st.multiselect("Statuts", STATUTS, default=STATUTS)
    explo = pay_f[pay_f["payment_status"].isin(statuts_sel)].sort_values("payment_date")
    st.dataframe(explo, use_container_width=True)
    st.download_button("Télécharger (CSV pseudonymisé)", explo.to_csv(index=False).encode("utf-8"),
                       "paiements_filtres.csv", "text/csv")
