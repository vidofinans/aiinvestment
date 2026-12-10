import streamlit as st
import pandas as pd
import plotly.express as px
import feedparser
from datetime import datetime, timedelta
import requests

st.set_page_config(page_title="Investering AI", page_icon="📈", layout="wide")

st.title("📈 Investering AI")
st.caption("AI gør arbejdet – overblik, analyse, risiko, nyheder og portefølje-påvirkning")

with st.sidebar:
    st.header("Upload portefølje")
    uploaded_file = st.file_uploader("Upload Nordnet Depotoversigt CSV", type=["csv"])
    st.caption("Nordnet → Min økonomi → Depotoversigt → Download (pil ned ved Børshandlede)")
    st.markdown("---")
    st.markdown("**Funktioner**")
    st.markdown("• AI-analyse & kritik")
    st.markdown("• Aktie-specifik risiko")
    st.markdown("• Rebalancing-beregner")
    st.markdown("• Live nyheder + påvirkning")

def parse_nordnet_csv(file):
    encodings = ["utf-16", "utf-16-le", "utf-8", "latin1", "cp1252", "iso-8859-1"]
    separators = ["\t", ";", ","]
    for enc in encodings:
        for sep in separators:
            try:
                file.seek(0)
                df = pd.read_csv(file, sep=sep, decimal=",", encoding=enc)
                df.columns = df.columns.str.strip()
                if "Navn" in df.columns and ("Værdi DKK" in df.columns or "Værdi" in df.columns):
                    return df
            except Exception:
                continue
    try:
        file.seek(0)
        df = pd.read_csv(file, sep="\t", decimal=",")
        df.columns = df.columns.str.strip()
        return df
    except Exception as e:
        st.error(f"Kunne ikke læse filen: {e}")
        return None

def clean_numbers(df):
    for col in ["Antal", "Værdi DKK", "Ureal.afkast %", "Afkast DKK", "Seneste kurs"]:
        if col in df.columns:
            if pd.api.types.is_numeric_dtype(df[col]):
                continue
            df[col] = (
                df[col].astype(str)
                .str.replace(".", "", regex=False)
                .str.replace(",", ".", regex=False)
            )
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df

def generate_ai_analysis(df):
    if df is None or df.empty:
        return "Ingen data."
    total = df["Værdi DKK"].sum()
    lines = []
    for _, row in df.iterrows():
        name = str(row.get("Navn", ""))
        val = row.get("Værdi DKK", 0)
        pct = (val / total * 100) if total > 0 else 0
        ret = row.get("Ureal.afkast %", 0)
        lines.append(f"- **{name}**: {pct:.1f}% (afkast {ret:.1f}%)")
    holdings = "\n".join(lines)
    return f"""
**Total værdi:** {total:,.0f} DKK

**Holdings**
{holdings}

**Risiko-niveau:** Moderat  
Porteføljen har en solid global ETF som kerne, men enkeltaktier vejer relativt tungt.

**Struktur til de næste 1-3 år**  
Fortsæt med at bygge ETF’en op (mål 60-70 %). Brug enkeltaktier som satellitter. Med løbende indskud kan du reducere koncentrationsrisikoen.

**Kritik**  
- God start med bred global eksponering.  
- Enkeltaktierne (især HDFC) øger volatiliteten.  
- Meget lille portefølje → hver position vejer tungt.

**Anbefaling**  
Øg andelen af den billige global-ETF over tid. Hold øje med regnskaber for Danske Bank og HDFC.

*Ikke investeringsrådgivning.*
"""

def stock_specific_insights(df):
    insights = []
    for _, row in df.iterrows():
        name = str(row.get("Navn", "")).lower()
        if "amundi" in name or "all country" in name or "world" in name:
            insights.append("**Amundi Prime All Country World ETF**  \nLav omkostning (TER 0,07 %), fysisk replikering, global large/mid-cap. Solid kerne. Lav specifik risiko ved enkelt-regnskaber.")
        elif "danske" in name:
            insights.append("**Danske Bank**  \nStabil nordisk bank med stærk kapitalisering. Relativt lav risiko for store negative overraskelser ved næste regnskab. Påvirkes af nordisk økonomi og renter.")
        elif "hdfc" in name:
            insights.append("**HDFC Bank ADR**  \nIndisk storbank med højere volatilitet og valuta-risiko. Næste regnskab kan give større udsving. Hold øje med indisk makro, renter og ledelse.")
    return insights

@st.cache_data(ttl=3600)
def fetch_news():
    queries = [
        "stock market OR aktiemarked when:7d",
        "Danske Bank when:7d",
        "HDFC Bank when:7d",
        "global markets OR emerging markets when:7d"
    ]
    all_news = []
    for q in queries:
        url = f"https://news.google.com/rss/search?q={q}&hl=da&gl=DK&ceid=DK:da"
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries[:5]:
                pub = entry.get("published", "")
                all_news.append({
                    "title": entry.get("title", ""),
                    "link": entry.get("link", ""),
                    "published": pub,
                    "summary": entry.get("summary", "")[:300] + "..." if entry.get("summary") else "",
                    "query": q.split(" when")[0]
                })
        except Exception:
            continue
    # Remove duplicates roughly
    seen = set()
    unique = []
    for n in all_news:
        if n["title"] not in seen:
            seen.add(n["title"])
            unique.append(n)
    return unique[:15]

def analyze_impact(news_item, portfolio_names):
    title = news_item["title"].lower()
    impact = "Generel markedspåvirkning – kan påvirke globale ETF’er."
    if any(word in title for word in ["danske bank", "danske"]):
        impact = "Direkte relevant for din Danske Bank-position. Kan påvirke kursen ved regnskab, guidance eller kapitalnyheder."
    elif any(word in title for word in ["hdfc", "india", "indien", "emerging"]):
        impact = "Relevant for din HDFC-position. Indisk makro, renter eller bank-specifikke nyheder kan give større udsving."
    elif any(word in title for word in ["rente", "inflation", "fed", "ecb", "centralbank"]):
        impact = "Kan påvirke hele porteføljen, især den globale ETF og bankaktier (rentefølsomme)."
    elif any(word in title for word in ["aktie", "market", "marked", "s&p", "nasdaq"]):
        impact = "Bred markedspåvirkning – relevant for din globale ETF."
    return impact

# Main
if uploaded_file is not None:
    df = parse_nordnet_csv(uploaded_file)
    if df is not None and not df.empty:
        df = clean_numbers(df)
        st.success("Portefølje indlæst")

        total_value = df["Værdi DKK"].sum()
        total_return = df["Afkast DKK"].sum() if "Afkast DKK" in df.columns else 0

        c1, c2, c3 = st.columns(3)
        c1.metric("Total værdi", f"{total_value:,.0f} DKK")
        c2.metric("Urealiseret afkast", f"{total_return:,.0f} DKK")
        c3.metric("Positioner", len(df))

        if "Værdi DKK" in df.columns and "Navn" in df.columns:
            fig = px.pie(df, values="Værdi DKK", names="Navn", hole=0.4, title="Fordeling")
            st.plotly_chart(fig, use_container_width=True)

        st.subheader("Holdings")
        cols = [c for c in ["Navn", "Antal", "Seneste kurs", "Værdi DKK", "Ureal.afkast %", "Afkast DKK"] if c in df.columns]
        st.dataframe(df[cols].style.format({
            "Værdi DKK": "{:,.0f}",
            "Ureal.afkast %": "{:.1f}%",
            "Afkast DKK": "{:,.0f}",
            "Seneste kurs": "{:.2f}"
        }), use_container_width=True, hide_index=True)

        st.subheader("AI-analyse & kritik")
        st.markdown(generate_ai_analysis(df))

        st.subheader("Aktie-specifik risiko")
        for insight in stock_specific_insights(df):
            st.info(insight)

        # Rebalancing
        st.subheader("Rebalancing-beregner")
        st.caption("Sæt mål-procenter og se, hvad du skal købe/sælge for at nå dem.")
        if "Navn" in df.columns:
            targets = {}
            for name in df["Navn"]:
                current_pct = (df.loc[df["Navn"] == name, "Værdi DKK"].iloc[0] / total_value * 100) if total_value > 0 else 0
                targets[name] = st.number_input(f"Mål % for {name}", min_value=0.0, max_value=100.0, value=float(round(current_pct, 1)), step=1.0, key=name)
            if st.button("Beregn rebalancing"):
                st.write("**Forslag:**")
                for name, target in targets.items():
                    current_val = df.loc[df["Navn"] == name, "Værdi DKK"].iloc[0]
                    target_val = total_value * target / 100
                    diff = target_val - current_val
                    action = "Køb" if diff > 0 else "Sælg"
                    st.write(f"- {name}: {action} ca. {abs(diff):,.0f} DKK")

        # Live News + Impact
        st.subheader("📰 Live nyheder (seneste uge) + portefølje-påvirkning")
        with st.spinner("Henter nyheder..."):
            news_list = fetch_news()
        if news_list:
            portfolio_names = [str(n).lower() for n in df["Navn"].tolist()] if "Navn" in df.columns else []
            for item in news_list:
                with st.expander(item["title"]):
                    st.write(item["summary"])
                    st.caption(f"Kilde: {item['published']}")
                    impact = analyze_impact(item, portfolio_names)
                    st.success(f"**Påvirkning på din portefølje:** {impact}")
                    st.markdown(f"[Læs mere]({item['link']})")
        else:
            st.info("Kunne ikke hente nyheder lige nu. Prøv igen senere.")

else:
    st.info("Upload din Nordnet CSV i sidebaren.")

st.markdown("---")
st.caption("MVP · Nyheder fra Google News · Ikke investeringsrådgivning · " + datetime.now().strftime("%d. %B %Y"))
