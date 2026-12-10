import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime

st.set_page_config(page_title="Investering AI", page_icon="📈", layout="wide")

# Moderne CSS
st.markdown("""
<style>
    .stApp {background-color: #0f1117;}
    .main .block-container {padding-top: 2rem; padding-bottom: 2rem;}
    h1 {font-weight: 600; letter-spacing: -0.5px;}
    .stMetric {
        background-color: #1a1d27;
        border: 1px solid #2a2e3a;
        border-radius: 12px;
        padding: 16px;
    }
    div[data-testid="stMetricValue"] {font-size: 1.6rem; font-weight: 600;}
    .stExpander {
        background-color: #1a1d27;
        border: 1px solid #2a2e3a;
        border-radius: 12px;
    }
    .stDataFrame {border-radius: 12px;}
    .stAlert {border-radius: 10px;}
</style>
""", unsafe_allow_html=True)

st.title("Investering AI")
st.caption("Din personlige AI-assistent til portefølje, risiko og nyheder")

# Sidebar
with st.sidebar:
    st.header("Upload portefølje")
    uploaded_file = st.file_uploader("Upload Nordnet Depotoversigt CSV", type=["csv"], label_visibility="collapsed")
    st.caption("Hent den fra Nordnet → Min økonomi → Depotoversigt → Download (pil ned ved Børshandlede)")
    st.markdown("---")
    st.markdown("**Kommende features**")
    st.markdown("• Live nyheder + AI-konklusioner  \n• Aktie-specifik risiko  \n• Bedre anbefalinger")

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
        return "Ingen data at analysere."
    
    total_value = df["Værdi DKK"].sum()
    holdings = []
    for _, row in df.iterrows():
        name = str(row.get("Navn", "Ukendt"))
        value = row.get("Værdi DKK", 0)
        pct = (value / total_value * 100) if total_value > 0 else 0
        ret = row.get("Ureal.afkast %", 0)
        holdings.append(f"- **{name}**: {pct:.1f}% (afkast: {ret:.1f}%)")
    
    holdings_text = "\n".join(holdings)
    
    return f"""
**Total værdi:** {total_value:,.0f} DKK

**Holdings**
{holdings_text}

**Overordnet**  
For nuftig start med global ETF som kerne og to enkeltaktier (core-satellite).

**Risiko**  
Moderat. ETF’en giver bred diversifikation. Enkeltaktierne øger volatiliteten.

**Til de næste år**  
Byg ETF’en op mod 60-70 %. Hold enkeltaktierne som satellitter.

**Anbefaling**  
Øg andelen af den billige ETF over tid. Hold øje med HDFC (højere volatilitet).

*Dette er ikke investeringsrådgivning.*
"""

# Main
if uploaded_file is not None:
    df = parse_nordnet_csv(uploaded_file)
    
    if df is not None and not df.empty:
        df = clean_numbers(df)
        st.success("Portefølje indlæst")
        
        total_value = df["Værdi DKK"].sum()
        total_return = df["Afkast DKK"].sum() if "Afkast DKK" in df.columns else 0
        
        col1, col2, col3 = st.columns(3)
        col1.metric("Total værdi", f"{total_value:,.0f} DKK")
        col2.metric("Urealiseret afkast", f"{total_return:,.0f} DKK")
        col3.metric("Positioner", len(df))
        
        # Pie chart
        if "Værdi DKK" in df.columns and "Navn" in df.columns:
            fig = px.pie(df, values="Værdi DKK", names="Navn", hole=0.45, title="Fordeling")
            fig.update_layout(
                showlegend=True,
                height=380,
                margin=dict(t=40, b=20, l=20, r=20),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font_color="#e0e0e0"
            )
            st.plotly_chart(fig, use_container_width=True)
        
        # Table
        st.subheader("Holdings")
        display_cols = [c for c in ["Navn", "Antal", "Seneste kurs", "Værdi DKK", "Ureal.afkast %", "Afkast DKK"] if c in df.columns]
        st.dataframe(
            df[display_cols].style.format({
                "Værdi DKK": "{:,.0f}",
                "Ureal.afkast %": "{:.1f}%",
                "Afkast DKK": "{:,.0f}",
                "Seneste kurs": "{:.2f}"
            }),
            use_container_width=True,
            hide_index=True
        )
        
        st.subheader("AI-analyse")
        st.markdown(generate_ai_analysis(df))
        
else:
    st.info("Upload din Nordnet CSV i sidebaren for at komme i gang.")

# News
st.markdown("---")
st.subheader("Nyheder + AI-konklusioner")

news_items = [
    ("Globale markeder: Fokus på renter og inflation",
     "Centralbanker holder øje med inflationsdata. Afventende stemning.",
     "Kan give kortsigtet volatilitet i globale ETF’er. Langsigtet mindre relevant."),
    ("Danske Bank: Stærk kapital og positiv guidance",
     "Banken har indsnævret forventningerne opad for 2026.",
     "Understøtter stabiliteten i din Danske Bank-position."),
    ("Indien / Emerging markets",
     "Indiske banker oplever vækst, men med fokus på marginer og ledelse.",
     "HDFC har højere volatilitet. Makro-nyheder kan skabe udsving.")
]

for title, summary, impact in news_items:
    with st.expander(title):
        st.write(summary)
        st.success(f"**AI:** {impact}")

st.caption("MVP-fase · Ikke investeringsrådgivning · " + datetime.now().strftime("%d. %B %Y"))
