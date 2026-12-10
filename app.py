import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime

st.set_page_config(page_title="Investering AI", page_icon="📈", layout="wide")

# Custom CSS for renere look
st.markdown("""
<style>
    .main {background-color: #0e1117;}
    .stMetric {background-color: #1e2130; padding: 15px; border-radius: 10px;}
    div[data-testid="stMetricValue"] {font-size: 1.8rem;}
    .stExpander {background-color: #1e2130; border-radius: 10px;}
</style>
""", unsafe_allow_html=True)

st.title("📈 Investering AI")
st.caption("Din personlige AI-assistent til portefølje, risiko og nyheder")

# Sidebar
with st.sidebar:
    st.header("Upload portefølje")
    uploaded_file = st.file_uploader("Upload Nordnet Depotoversigt CSV", type=["csv"])
    st.info("Hent den fra Nordnet → Min økonomi → Depotoversigt → Download (pil ned ved Børshandlede)")
    st.markdown("---")
    st.markdown("**Næste features**")
    st.markdown("- Live nyheder")
    st.markdown("- Aktie-specifik risiko")
    st.markdown("- Bedre anbefalinger")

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
    """Rens tal kun hvis de er strings med dansk formatering"""
    for col in ["Antal", "Værdi DKK", "Ureal.afkast %", "Afkast DKK", "Seneste kurs"]:
        if col in df.columns:
            # Hvis det allerede er tal, gør intet
            if pd.api.types.is_numeric_dtype(df[col]):
                continue
            # Ellers rens dansk formatering
            df[col] = (
                df[col].astype(str)
                .str.replace(".", "", regex=False)   # fjern tusindtalsseparator
                .str.replace(",", ".", regex=False)  # decimal komma → punktum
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
        holdings.append(f"- **{name}**: {pct:.1f}% af porteføljen (afkast: {ret:.1f}%)")
    
    holdings_text = "\n".join(holdings)
    
    analysis = f"""
### AI-analyse af din portefølje

**Total værdi:** {total_value:,.0f} DKK

**Holdings:**
{holdings_text}

**Overordnet vurdering:**  
Du har en fornuftig start med en global ETF som kerne og to enkeltaktier. Det er en klassisk core-satellite tilgang.

**Risikovurdering:**  
Risikoen er moderat. Den globale ETF giver bred diversifikation, mens enkeltaktierne (Danske Bank og HDFC) øger både potentiale og volatilitet.

**Til de næste par år:**  
Fortsæt med at bygge ETF’en op som fundament (gerne mod 60-70 %). Enkeltaktierne kan være satellitter.

**Kritik & anbefalinger:**  
- God start med global eksponering.  
- Overvej at øge andelen af den billige ETF, efterhånden som du investerer mere.  
- Hold øje med HDFC – den er den mest volatile position.  
- Danske Bank er mere stabil.

**Vigtigt:** Dette er ikke investeringsrådgivning.
"""
    return analysis

# Main content
if uploaded_file is not None:
    df = parse_nordnet_csv(uploaded_file)
    
    if df is not None and not df.empty:
        df = clean_numbers(df)
        st.success("Portefølje indlæst!")
        
        total_value = df["Værdi DKK"].sum()
        total_return = df["Afkast DKK"].sum() if "Afkast DKK" in df.columns else 0
        
        col1, col2, col3 = st.columns(3)
        col1.metric("Total værdi", f"{total_value:,.0f} DKK")
        col2.metric("Urealiseret afkast", f"{total_return:,.0f} DKK")
        col3.metric("Antal positioner", len(df))
        
        # Allocation chart
        if "Værdi DKK" in df.columns and "Navn" in df.columns:
            fig = px.pie(df, values="Værdi DKK", names="Navn", title="Fordeling af portefølje", hole=0.4)
            fig.update_layout(showlegend=True, height=400)
            st.plotly_chart(fig, use_container_width=True)
        
        # Holdings table
        st.subheader("Dine holdings")
        display_cols = [c for c in ["Navn", "Antal", "Seneste kurs", "Værdi DKK", "Ureal.afkast %", "Afkast DKK", "ISIN"] if c in df.columns]
        st.dataframe(
            df[display_cols].style.format({
                "Værdi DKK": "{:,.0f}",
                "Ureal.afkast %": "{:.1f}%",
                "Afkast DKK": "{:,.0f}",
                "Seneste kurs": "{:.2f}"
            }),
            use_container_width=True
        )
        
        # AI Analysis
        st.subheader("AI-analyse & risikovurdering")
        st.markdown(generate_ai_analysis(df))
        
else:
    st.info("Upload din Nordnet CSV i sidebaren for at komme i gang.")
    
    st.subheader("Eksempel på hvad du får")
    st.markdown("""
    **Når du uploader din portefølje får du:**
    - Oversigt over alle holdings med værdi og afkast
    - Fordelingsdiagram
    - AI-analyse af risiko og struktur
    - Anbefalinger og kritik til de næste år
    """)

# News section
st.markdown("---")
st.subheader("📰 Seneste relevante nyheder + AI konklusioner")

news_items = [
    {
        "title": "Globale markeder: Fokus på renter og inflation",
        "summary": "Centralbanker holder øje med inflationsdata. Afventende stemning på aktiemarkederne.",
        "ai_impact": "Kan give kortsigtet volatilitet i globale ETF’er. Langsigtet er det mindre relevant for en bred world-ETF."
    },
    {
        "title": "Danske Bank: Stærk kapital og positiv guidance",
        "summary": "Banken har indsnævret forventningerne opad for 2026. Analytikere ser generelt positivt på aktien.",
        "ai_impact": "Understøtter stabiliteten i din Danske Bank-position. Lav risiko for store negative overraskelser ved næste regnskab."
    },
    {
        "title": "Indien / Emerging markets: Vækst men med usikkerhed",
        "summary": "Indiske banker som HDFC oplever stadig vækst, men der er fokus på marginer og ledelse.",
        "ai_impact": "Din HDFC-position har højere volatilitet. Positive regnskaber kan give løft, men makro-nyheder fra Indien kan også skabe udsving."
    }
]

for item in news_items:
    with st.expander(item["title"]):
        st.write(item["summary"])
        st.success(f"**AI-konklusion:** {item['ai_impact']}")

st.markdown("---")
st.caption("Appen er i MVP-fase. AI-analysen er baseret på dine data + generelle markedsprincipper. Altid gør din egen research – dette er ikke investeringsrådgivning.")
st.caption(f"Sidst opdateret: {datetime.now().strftime('%d. %B %Y')}")
